"""Tests for ``factory_dashboard.reports``: a week's numbers, by local Monday (f59-01), and the
Reports page (f59-02)."""

import json
import re
import sqlite3
import time
from datetime import UTC, date, datetime, timedelta, timezone
from html import unescape
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from factory_dashboard import queries
from factory_dashboard.app import usd
from factory_dashboard.reports import (
    PLANTING,
    STEERING,
    CardTime,
    OwnerTime,
    Week,
    WhoRow,
    _book,
    _by_project,
    _every_job,
    by_project,
    charts,
    claude_week,
    monday_of,
    owner_time,
    read_blocks,
    series,
    tile_lines,
    time_rows,
    week,
    weeks,
    who_did_what,
)
from runner import metrics
from tests.factory_dashboard.conftest import MACHINE, NOW, open_page
from tests.layout import DISPLAY, PHONE, layout_problems

FACTORY = "softfield"
TRAVEL = "travel-companion"
BOTH = [FACTORY, TRAVEL]
QWEN = "local-qwen"
OPUS = "claude-opus"
SONNET = "claude-sonnet"
# No lead ticket carries a difficulty, so savings price each line at the seed rate.
SEED = queries.SEED_DOLLARS_PER_LINE


def _at(month: int, day: int, hour: int, minute: int = 0) -> datetime:
    """Local time on that date, with that date's own offset (summer time ends 25 Oct)."""
    return datetime(2026, month, day, hour, minute).astimezone()


def _job(conn, run, ticket, role, agent, start, minutes, outcome="passed", cost=None):
    """One job on ``ticket``; ``minutes=None`` leaves it running, with no ``ended``."""
    job = metrics.start_job(
        conn,
        run,
        ticket_id=ticket,
        milestone_id=None,
        role=role,
        agent=agent,
        attempt=1,
        started=start.isoformat(),
    )
    if minutes is not None:
        ended = (start + timedelta(minutes=minutes)).isoformat()
        metrics.finish_job(conn, job, ended=ended, outcome=outcome, cost_usd=cost)


@pytest.fixture
def db(tmp_path):
    """Two projects over three weeks: 28 Sep (one job), 5 Oct (none), 12 Oct and 19 Oct.

    Week of 12 Oct, softfield: f1-01 qwen passed (30 min, 100 lines, milestone m1, which ends
    15 Oct), f1-02 Opus lead-ticket passed ($3, 60 min), f1-03 qwen timeout (60 min, a cost
    that isn't Claude's), f1-04 qwen passed Sunday 18 Oct 23:30 (15 min).
    Week of 19 Oct, softfield: f1-05 qwen passed Monday 19 Oct 00:10 (10 min), f1-06 Opus
    escalation passed ($2, 30 min), f1-07 qwen still running. travel-companion: t-01 qwen
    passed (60 min, 50 lines, milestone t1, which ends 21 Oct), t-02 Opus lead-ticket passed
    ($1, 30 min). Week of 28 Sep, travel-companion: t-00 qwen failed (20 min).
    """
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        factory = metrics.upsert_project(conn, FACTORY)
        travel = metrics.upsert_project(conn, TRAVEL)
        m1 = metrics.upsert_milestone(conn, factory, "m1", ended=_at(10, 15, 12).isoformat())
        t1 = metrics.upsert_milestone(conn, travel, "t1", ended=_at(10, 21, 12).isoformat())
        run = metrics.upsert_run(conn, factory, "20261012-090000")
        trip = metrics.upsert_run(conn, travel, "20260929-090000")

        def ticket(project, key, milestone=None, kind="developer", merged_by=None, lines=None):
            return metrics.upsert_ticket(
                conn,
                project,
                key,
                milestone_id=milestone,
                kind=kind,
                merged_by=merged_by,
                commit="a" * 40 if merged_by else None,
                lines_changed=lines,
            )

        f101 = ticket(factory, "f1-01", m1, merged_by=QWEN, lines=100)
        _job(conn, run, f101, "developer", QWEN, _at(10, 13, 10), 30)
        f102 = ticket(factory, "f1-02", m1, kind="lead", merged_by=OPUS, lines=20)
        _job(conn, run, f102, "lead-ticket", OPUS, _at(10, 13, 11), 60, cost=3.0)
        f103 = ticket(factory, "f1-03")
        _job(conn, run, f103, "developer", QWEN, _at(10, 14, 9), 60, "timeout", cost=5.0)
        f104 = ticket(factory, "f1-04")
        _job(conn, run, f104, "developer", QWEN, _at(10, 18, 23, 30), 15)
        f105 = ticket(factory, "f1-05")
        _job(conn, run, f105, "developer", QWEN, _at(10, 19, 0, 10), 10)
        f106 = ticket(factory, "f1-06")
        _job(conn, run, f106, "escalation", OPUS, _at(10, 20, 10), 30, cost=2.0)
        f107 = ticket(factory, "f1-07")
        _job(conn, run, f107, "developer", QWEN, _at(10, 21, 9), None)

        t00 = ticket(travel, "t-00")
        _job(conn, trip, t00, "developer", QWEN, _at(9, 29, 10), 20, "failed")
        t01 = ticket(travel, "t-01", t1, merged_by=QWEN, lines=50)
        _job(conn, trip, t01, "developer", QWEN, _at(10, 20, 9), 60)
        t02 = ticket(travel, "t-02", t1, kind="lead", merged_by=OPUS, lines=10)
        _job(conn, trip, t02, "lead-ticket", OPUS, _at(10, 20, 11), 30, cost=1.0)
    finally:
        conn.close()
    return queries.connect(path)


def test_a_week_for_two_projects_counts_both(db):
    found = week(db, BOTH, date(2026, 10, 19))
    assert found.monday == date(2026, 10, 19)
    assert found.milestones_done == 1  # t1
    assert found.merged == {QWEN: 2, OPUS: 1}  # f1-05, t-01; t-02 (an escalation isn't one)
    assert found.escalations == 1
    assert found.timeouts == 0


def test_a_week_for_one_project_counts_only_its_own(db):
    found = week(db, [FACTORY], date(2026, 10, 19))
    assert found.milestones_done == 0  # t1 is travel-companion's
    assert found.merged == {QWEN: 1}  # f1-05 only
    assert found.dollars == {"escalation": 2.0}
    assert found.savings == 0
    assert week(db, [TRAVEL], date(2026, 10, 19)).merged == {QWEN: 1, OPUS: 1}


def test_sunday_late_counts_in_its_week_and_monday_early_in_the_next(db):
    # f1-04 starts Sunday 18 Oct 23:30 local, f1-05 Monday 19 Oct 00:10 local: in UTC both
    # fall on Sunday, so a week cut in UTC would put f1-05 in the week of 12 Oct.
    assert week(db, [FACTORY], date(2026, 10, 12)).merged == {QWEN: 2, OPUS: 1}
    assert week(db, [FACTORY], date(2026, 10, 19)).merged == {QWEN: 1}


def test_dollars_are_by_role_and_only_claudes(db):
    found = week(db, BOTH, date(2026, 10, 19))
    assert found.dollars == {"escalation": pytest.approx(2.0), "lead-ticket": pytest.approx(1.0)}
    # f1-03's $5 is a local agent's, so the week of 12 Oct has only the lead ticket's $3.
    assert week(db, BOTH, date(2026, 10, 12)).dollars == {"lead-ticket": pytest.approx(3.0)}


def test_hours_are_by_agent_and_leave_out_a_running_job(db):
    found = week(db, BOTH, date(2026, 10, 19))
    # qwen: f1-05 10 min + t-01 60 min; f1-07 has no ended. Opus: 30 + 30 min.
    assert found.hours == {QWEN: pytest.approx(70 / 60), OPUS: pytest.approx(1.0)}


def test_developer_attempts_and_passed_are_by_agent(db):
    found = week(db, BOTH, date(2026, 10, 12))
    assert found.attempts == {QWEN: 3}  # f1-01, f1-03, f1-04; the lead ticket isn't one
    assert found.passed == {QWEN: 2}
    assert found.rate == pytest.approx(2 / 3)
    later = week(db, BOTH, date(2026, 10, 19))
    assert later.attempts == {QWEN: 3}  # f1-05, f1-07 (running), t-01
    assert later.passed == {QWEN: 2}


def test_a_week_with_no_developer_attempt_has_no_rate(db):
    found = week(db, BOTH, date(2026, 10, 5))
    assert found.attempts == {}
    assert found.rate is None


def test_each_number_has_the_week_before(db):
    found = week(db, BOTH, date(2026, 10, 19))
    before = found.previous
    assert before is not None
    assert before.monday == date(2026, 10, 12)
    assert before.previous is None
    assert before.milestones_done == 1  # m1
    assert before.merged == {QWEN: 2, OPUS: 1}
    assert before.timeouts == 1
    assert before.escalations == 0
    assert before.hours == {QWEN: pytest.approx(1.75), OPUS: pytest.approx(1.0)}
    assert before.savings == pytest.approx(100 * SEED)


def test_savings_sum_the_milestones_that_ended_in_the_week(db):
    assert week(db, BOTH, date(2026, 10, 12)).savings == pytest.approx(100 * SEED)  # m1
    assert week(db, BOTH, date(2026, 10, 19)).savings == pytest.approx(50 * SEED)  # t1
    assert week(db, BOTH, date(2026, 10, 19)).savings == pytest.approx(
        queries.savings(db, TRAVEL, "t1").net
    )


# --- the last attempts (f294-05, ADR 58 item 7) -------------------------------------------

COPILOT = "copilot-auto"
REAL_QWEN = "local-qwen3.6-35b-a3b"  # the live id: its label drops the version


def _last_attempts(tmp_path):
    """Week of 2 Nov, softfield. s-01: Sonnet's last attempt passed ($0.50). s-02: Sonnet's
    failed ($0.75), then Opus's escalation ($2). q-01: Copilot's direction, then Qwen's last
    attempt passed. q-02: Copilot's direction, Qwen's second try, then Qwen's last attempt
    failed: the direction isn't the job just before it, so that one is alone."""
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        factory = metrics.upsert_project(conn, FACTORY)
        run = metrics.upsert_run(conn, factory, "20261102-090000")

        def ticket(key):
            return metrics.upsert_ticket(conn, factory, key, milestone_id=None, kind="developer")

        s01, s02, q01, q02 = (ticket(k) for k in ("s-01", "s-02", "q-01", "q-02"))
        _job(conn, run, s01, "last-attempt", SONNET, _at(11, 2, 10), 20, cost=0.5)
        _job(conn, run, s02, "last-attempt", SONNET, _at(11, 3, 10), 20, "failed", cost=0.75)
        _job(conn, run, s02, "escalation", OPUS, _at(11, 3, 11), 30, cost=2.0)
        _job(conn, run, q01, "direction", COPILOT, _at(11, 4, 9), 5)
        _job(conn, run, q01, "last-attempt", REAL_QWEN, _at(11, 4, 10), 30)
        _job(conn, run, q02, "direction", COPILOT, _at(11, 5, 8), 5)
        _job(conn, run, q02, "developer", REAL_QWEN, _at(11, 5, 9), 30, "failed")
        _job(conn, run, q02, "last-attempt", REAL_QWEN, _at(11, 5, 10), 30, "failed")
    finally:
        conn.close()
    return queries.connect(path)


def test_the_weeks_last_attempts_are_by_who_took_them_with_the_escalations_dollars(tmp_path):
    found = week(_last_attempts(tmp_path), [FACTORY], date(2026, 11, 2)).last_attempts
    assert [(r.label, r.attempts, r.passed) for r in found] == [
        ("Qwen after Copilot's direction", 1, 1),
        ("Qwen alone", 1, 0),
        ("Sonnet", 2, 1),
    ]
    assert [r.dollars for r in found] == [0.0, 0.0, pytest.approx(0.5 + 0.75 + 2.0)]


def test_a_week_with_no_last_attempt_has_no_rows(db):
    assert week(db, BOTH, date(2026, 10, 19)).last_attempts == []


def _stopped(tmp_path, jobs):
    """Week of 2 Nov, softfield: ``jobs`` in turn, an hour apart, on one ticket, each
    ``(role, agent, outcome, note, cost)`` and 10 minutes long."""
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        factory = metrics.upsert_project(conn, FACTORY)
        run = metrics.upsert_run(conn, factory, "20261102-090000")
        ticket = metrics.upsert_ticket(conn, factory, "s-01", kind="developer")
        for hour, (role, agent, outcome, note, cost) in enumerate(jobs, 9):
            job = metrics.start_job(
                conn, run, ticket_id=ticket, milestone_id=None, role=role, agent=agent, attempt=1,
                started=_at(11, 2, hour).isoformat(),
            )  # fmt: skip
            metrics.finish_job(
                conn, job, ended=_at(11, 2, hour, 10).isoformat(), outcome=outcome, note=note,
                cost_usd=cost,
            )  # fmt: skip
    finally:
        conn.close()
    return queries.connect(path)


def test_a_stopped_job_is_no_attempt_in_the_week_but_its_hours_count(tmp_path):
    db = _stopped(
        tmp_path,
        [
            ("developer", QWEN, "failed", "paused by you", None),
            ("developer", QWEN, "passed", None, None),
        ],
    )
    found = week(db, [FACTORY], date(2026, 11, 2))
    assert (found.attempts, found.passed, found.jobs) == ({QWEN: 1}, {QWEN: 1}, 2)
    assert found.hours == {QWEN: pytest.approx(20 / 60)}


def test_a_stopped_last_attempt_does_not_hide_copilots_direction(tmp_path):
    db = _stopped(
        tmp_path,
        [
            ("direction", COPILOT, "passed", None, None),
            ("last-attempt", REAL_QWEN, "failed", "paused by you", None),
            ("last-attempt", REAL_QWEN, "passed", None, None),
        ],
    )
    found = week(db, [FACTORY], date(2026, 11, 2)).last_attempts
    assert [(r.label, r.attempts, r.passed) for r in found] == [
        ("Qwen after Copilot's direction", 1, 1)
    ]


def test_a_stopped_last_attempts_dollars_still_count(tmp_path):
    db = _stopped(
        tmp_path,
        [
            ("last-attempt", SONNET, "failed", "paused by you", 0.4),
            ("last-attempt", SONNET, "passed", None, 0.5),
        ],
    )
    [row] = week(db, [FACTORY], date(2026, 11, 2)).last_attempts
    assert (row.attempts, row.passed) == (1, 1)
    assert row.dollars == pytest.approx(0.9)


@pytest.mark.parametrize(("agent", "cost", "rows"), [(QWEN, None, 0), (SONNET, 0.4, 1)])
def test_a_ticket_only_stopped_is_no_last_attempt(tmp_path, agent, cost, rows):
    """A free agent's leaves no row; a paid one's keeps its dollars, with no attempt."""
    db = _stopped(tmp_path, [("last-attempt", agent, "failed", "paused by you", cost)])
    found = week(db, [FACTORY], date(2026, 11, 2))
    assert found.attempts == {}
    assert [(r.attempts, r.passed, r.dollars) for r in found.last_attempts] == [(0, 0, cost)] * rows


# --- the tickets Claude took as it had room (f454-01) -------------------------------------

ROOM_WHY = "claude-sonnet takes attempt 1, as Claude has room (36 points under today's pace): ok"
RESET = datetime(2026, 12, 28, 16, tzinfo=UTC)


def _utc(day: int, hour: int) -> datetime:
    return datetime(2026, 12, day, hour, tzinfo=UTC)


def _room(tmp_path, jobs=(), readings=()):
    """softfield and travel-companion: ``jobs`` as ``(project, ticket, agent, started, outcome,
    cost, routing_reason)`` developer attempts, ``readings`` of Claude's week as ``(agent, at,
    used, resets_at)``."""
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        projects = {name: metrics.upsert_project(conn, name) for name in BOTH}
        runs = {n: metrics.upsert_run(conn, p, "20261221-090000") for n, p in projects.items()}
        for attempt, (project, key, agent, started, outcome, cost, why) in enumerate(jobs, 1):
            ticket = metrics.upsert_ticket(conn, projects[project], key, kind="developer")
            job = metrics.start_job(
                conn, runs[project], ticket_id=ticket, milestone_id=None, role="developer",
                agent=agent, attempt=attempt, started=started.isoformat(), routing_reason=why,
            )  # fmt: skip
            ended = (started + timedelta(minutes=10)).isoformat()
            metrics.finish_job(conn, job, ended=ended, outcome=outcome, cost_usd=cost)
        for agent, at, used, resets_at in readings:
            metrics.add_usage_event(
                conn, agent, at.isoformat(), "reading", window="seven_day", value=used,
                resets_at=resets_at.isoformat(),
            )  # fmt: skip
    finally:
        conn.close()
    return queries.connect(path)


ONE_READING = [(SONNET, _utc(27, 9), 0.6, RESET)]


def test_claudes_week_is_the_seven_days_up_to_its_reset(tmp_path):
    jobs = [
        (FACTORY, "a-01", SONNET, _utc(21, 10), "passed", 9.0, ROOM_WHY),  # the week before's
        (TRAVEL, "a-02", SONNET, _utc(28, 10), "passed", 0.5, ROOM_WHY),
    ]
    found = claude_week(_room(tmp_path, jobs, ONE_READING), date(2026, 12, 21))
    assert found is not None
    assert (found.tickets, found.merged) == (1, 1)
    assert found.dollars == pytest.approx(0.5)
    assert found.resets_at == RESET


def test_a_ticket_taken_twice_is_one_and_an_unmarked_attempt_is_none(tmp_path):
    jobs = [
        (FACTORY, "a-01", SONNET, _utc(22, 9), "failed", 0.4, ROOM_WHY),
        (FACTORY, "a-01", SONNET, _utc(22, 10), "passed", 0.5, ROOM_WHY),
        (FACTORY, "a-02", SONNET, _utc(22, 11), "passed", 3.0, "claude-sonnet takes attempt 1"),
        (FACTORY, "a-03", SONNET, _utc(22, 12), "passed", 3.0, None),
    ]
    found = claude_week(_room(tmp_path, jobs, ONE_READING), date(2026, 12, 21))
    assert found is not None
    assert (found.tickets, found.merged) == (1, 1)
    assert found.dollars == pytest.approx(0.9)


def test_the_unused_share_is_the_last_readings_whichever_claude_model_read_it(tmp_path):
    later = timezone(timedelta(hours=10))  # its text sorts after the others', its time doesn't
    readings = [
        (SONNET, _utc(23, 9), 0.72, RESET),
        (OPUS, _utc(27, 8), 0.48, RESET),
        (SONNET, _utc(27, 7).astimezone(later), 0.0, RESET),
        (QWEN, _utc(27, 9), 0.9, RESET),  # not Claude's
        (OPUS, _utc(28, 17), 0.03, RESET + timedelta(days=7)),  # the next week's
    ]
    found = claude_week(_room(tmp_path, readings=readings), date(2026, 12, 21))
    assert found is not None
    assert found.unused == pytest.approx(0.52)
    assert found.read_at == _utc(27, 8)
    assert (found.tickets, found.merged, found.dollars) == (0, 0, 0)


@pytest.mark.parametrize(
    ("used", "since"),
    [
        ([0.98, 0.99, 1.0, 1.0], 1),  # read on for days after it ran out, as real weeks are
        ([1.0, 0.0, 0.5, 0.67], None),  # the meter fell: the week came back
        ([1.0, 0.0, 0.98, 0.99], 3),
    ],
)
def test_a_spent_week_ran_out_at_its_first_full_reading_not_its_last(tmp_path, used, since):
    at = [_utc(24, 21), _utc(25, 5), _utc(25, 9), _utc(26, 7)]
    readings = [(OPUS, moment, share, RESET) for moment, share in zip(at, used, strict=True)]
    found = claude_week(_room(tmp_path, readings=readings), date(2026, 12, 21))
    assert found is not None
    assert found.read_at == at[-1]
    assert found.full_since == (None if since is None else at[since])


def test_a_week_with_no_reading_for_its_reset_has_no_claude_week(tmp_path):
    db = _room(
        tmp_path, [(FACTORY, "a-01", SONNET, _utc(22, 9), "passed", 0.4, ROOM_WHY)], ONE_READING
    )
    assert claude_week(db, date(2026, 12, 14)) is None
    assert claude_week(db, date(2026, 12, 28)) is None
    assert week(db, BOTH, date(2026, 12, 21)).claude is None  # only report_scopes fills it


def _mondays_since(first: date) -> list[date]:
    today = datetime.now().astimezone().date()
    monday = today - timedelta(days=today.weekday())
    found = []
    while monday >= first:
        found.append(monday)
        monday -= timedelta(days=7)
    return found


def test_weeks_lists_every_monday_since_the_first_job_newest_first(db):
    found = weeks(db, BOTH)
    assert found == _mondays_since(date(2026, 9, 28))
    assert date(2026, 10, 5) in found  # a week with no job
    assert weeks(db, [FACTORY])[-1] == date(2026, 10, 12)
    assert weeks(db, []) == []


def test_series_is_the_same_weeks_oldest_first(db):
    found = series(db, BOTH)
    assert [w.monday for w in found] == _mondays_since(date(2026, 9, 28))[::-1]
    assert [w.milestones_done for w in found[:4]] == [0, 0, 1, 1]
    assert found[2].previous is not None
    assert found[2].previous.monday == date(2026, 10, 5)


# --- the owner's time (f86-01) ----------------------------------------------------------


def _owner(tmp_path, presses=(), items=(), titles=()):
    """The metrics database at ``tmp_path`` (the ``db`` fixture's, when a test uses both) with
    the owner's ``presses`` (project, kind, subject, created: a datetime or the exact text),
    the desk's ``items`` (project, created, resolved or None) and cards' ``titles``."""
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        ids = {name: metrics.upsert_project(conn, name) for name in BOTH}
        for project, kind, subject, at in presses:
            created = at if isinstance(at, str) else at.isoformat()
            metrics.add_request(conn, ids[project], kind, subject, None, created)
        for number, (project, created, resolved) in enumerate(items):
            item = metrics.upsert_owner_item(
                conn, ids[project], "verdict", f"item-{number}", created=created.isoformat()
            )
            if resolved is not None:
                metrics.resolve_owner_item(conn, item, resolved.isoformat())
        for project, key, title in titles:
            metrics.upsert_milestone(conn, ids[project], key, title=title)
    finally:
        conn.close()
    return queries.connect(path)


WEEK = date(2026, 10, 19)


def test_three_actions_make_22_minutes_in_two_sittings(tmp_path):
    at = [_at(10, 20, 10, 0), _at(10, 20, 10, 12), _at(10, 20, 11, 0)]
    db = _owner(tmp_path, presses=[(FACTORY, "message", "f158", t) for t in at])
    found = owner_time(db, [FACTORY], WEEK)
    # 10:00 starts a sitting (5), 10:12 continues it (12), 11:00 is 48 min later (5).
    assert found.hours == pytest.approx(22 / 60)
    assert found.sittings == 2
    assert found.days == 1
    assert found.actions == {"message": 3}


def test_offsets_are_ordered_and_subtracted_as_datetimes(tmp_path):
    later, earlier = "2026-10-20T10:00:00+01:00", "2026-10-20T09:10:00+00:00"
    db = _owner(
        tmp_path, presses=[(FACTORY, "message", "f1", later), (FACTORY, "approve", "f1", earlier)]
    )
    found = owner_time(db, [FACTORY], WEEK)
    # 09:00 UTC, then 09:10 UTC: 5 + 10 minutes. As text, 09:10 would come first and the
    # gap be -10 minutes (-5 minutes in all).
    assert found.hours == pytest.approx(15 / 60)
    assert found.sittings == 1


def test_by_card_has_the_cards_title_planting_and_steering_most_minutes_first(tmp_path):
    db = _owner(
        tmp_path,
        presses=[
            (FACTORY, "message", "f158-milestones-don-t", _at(10, 20, 10, 0)),
            (FACTORY, "approve", "f158-milestones-don-t", _at(10, 20, 10, 12)),
            (FACTORY, "message", "f158", _at(10, 20, 11, 0)),
            # a plant goes to Planting even when its subject looks like a card
            (FACTORY, "plant", "f200-a-new-idea", _at(10, 20, 14, 0)),
            (FACTORY, "pause", None, _at(10, 20, 15, 0)),
            (FACTORY, "reserve", "five_hour", _at(10, 20, 15, 10)),
        ],
        titles=[(FACTORY, "f158-milestones-don-t", "Milestones don't matter")],
    )
    assert owner_time(db, [FACTORY], WEEK).by_card == [
        CardTime("f158", FACTORY, "Milestones don't matter", 22.0),
        CardTime(None, None, STEERING, 15.0),  # 5 for the pause, 10 for the reserve
        CardTime(None, None, PLANTING, 5.0),
    ]


def test_one_card_key_on_two_projects_is_two_cards_each_with_its_project(tmp_path):
    db = _owner(
        tmp_path,
        presses=[
            (FACTORY, "message", "f1", _at(10, 20, 10, 0)),
            (TRAVEL, "message", "f1-first-trip", _at(10, 20, 10, 10)),
        ],
        titles=[(FACTORY, "f1", "Factory line"), (TRAVEL, "f1-first-trip", "First trip")],
    )
    assert owner_time(db, BOTH, WEEK).by_card == [
        CardTime("f1", TRAVEL, "First trip", 10.0),
        CardTime("f1", FACTORY, "Factory line", 5.0),
    ]


def test_one_project_counts_its_own_actions_and_items_and_two_count_both(tmp_path):
    db = _owner(
        tmp_path,
        presses=[
            (FACTORY, "message", "f1", _at(10, 20, 10, 0)),
            (TRAVEL, "message", "f1", _at(10, 20, 10, 10)),
        ],
        items=[
            (FACTORY, _at(10, 20, 8), _at(10, 20, 9)),
            (TRAVEL, _at(10, 20, 8), _at(10, 20, 11)),
        ],
    )
    factory, travel = owner_time(db, [FACTORY], WEEK), owner_time(db, [TRAVEL], WEEK)
    both = owner_time(db, BOTH, WEEK)
    # One sitting over both projects: the switch to travel-companion counts its 10 min gap.
    assert [f.hours for f in (factory, travel, both)] == pytest.approx([5 / 60, 10 / 60, 15 / 60])
    assert [f.sittings for f in (factory, travel, both)] == [1, 1, 1]
    assert [f.waited_items for f in (factory, travel, both)] == [1, 1, 2]
    assert [f.waited_hours for f in (factory, travel, both)] == pytest.approx([1.0, 3.0, 2.0])


def test_waited_is_the_median_over_items_resolved_in_the_week(tmp_path):
    db = _owner(
        tmp_path,
        items=[
            (FACTORY, _at(10, 19, 8), _at(10, 19, 9)),  # 1 h
            (FACTORY, _at(10, 20, 8), _at(10, 20, 10)),  # 2 h
            (FACTORY, _at(10, 21, 8), _at(10, 21, 14)),  # 6 h
            (FACTORY, _at(10, 17, 8), _at(10, 18, 14)),  # 30 h, resolved the week before
            (FACTORY, _at(10, 20, 8), None),  # still open
        ],
    )
    found = owner_time(db, [FACTORY], WEEK)
    assert found.waited_items == 3
    assert found.waited_hours == pytest.approx(2.0)
    empty = owner_time(db, [FACTORY], date(2026, 10, 26))
    assert empty.waited_items == 0
    assert empty.waited_hours is None


def test_week_has_the_owners_time_with_the_week_before(tmp_path):
    db = _owner(
        tmp_path,
        presses=[
            (FACTORY, "message", "f1", _at(10, 13, 10, 0)),
            (FACTORY, "message", "f1", _at(10, 20, 10, 0)),
            (FACTORY, "message", "f1", _at(10, 20, 10, 30)),
        ],
        items=[
            (FACTORY, _at(10, 14, 8), _at(10, 14, 11)),
            (FACTORY, _at(10, 21, 8), _at(10, 21, 9)),
        ],
    )
    owner = week(db, [FACTORY], WEEK).owner
    assert owner is not None
    assert owner.hours == pytest.approx(10 / 60)
    assert owner.hours_before == pytest.approx(5 / 60)
    assert owner.waited_hours == pytest.approx(1.0)
    assert owner.waited_hours_before == pytest.approx(3.0)
    first = week(db, [FACTORY], date(2026, 10, 12)).owner
    assert first is not None
    assert first.hours_before is None  # the week of 5 Oct wasn't recorded
    assert first.waited_hours_before is None
    assert week(db, [FACTORY], date(2026, 10, 5)).owner is None


def test_series_has_the_owners_hours_from_the_first_recorded_week(db, tmp_path):
    # ``db`` writes the jobs (weeks from 28 Sep); ``_owner`` adds to the same file.
    conn = _owner(
        tmp_path,
        presses=[
            (TRAVEL, "message", "f1", _at(10, 13, 10, 0)),
            (FACTORY, "message", "f1", _at(10, 20, 10, 0)),
        ],
    )
    found = series(conn, BOTH)
    assert [w.owner for w in found[:2]] == [None, None]  # 28 Sep, 5 Oct
    assert [w.owner.hours for w in found[2:4] if w.owner] == [
        pytest.approx(5 / 60),
        pytest.approx(5 / 60),
    ]
    assert all(w.owner is not None and w.owner.hours == 0 for w in found[4:])


# --- who did what (f59-02) -----------------------------------------------------------------


def _who(rows: list[WhoRow]) -> list[tuple[str, str, int, int, float, float]]:
    return [
        (r.agent, r.role, r.jobs, r.passed, round(r.hours, 3), round(r.dollars, 3)) for r in rows
    ]


def test_who_did_what_is_by_agent_and_role(db):
    assert _who(who_did_what(db, BOTH, date(2026, 10, 19))) == [
        (OPUS, "escalation", 1, 1, 0.5, 2.0),
        (OPUS, "lead-ticket", 1, 1, 0.5, 1.0),
        # f1-07 still runs: a job, not passed, no hours yet
        (QWEN, "developer", 3, 2, round(70 / 60, 3), 0.0),
    ]
    assert _who(who_did_what(db, [TRAVEL], date(2026, 10, 19))) == [
        (OPUS, "lead-ticket", 1, 1, 0.5, 1.0),
        (QWEN, "developer", 1, 1, 1.0, 0.0),
    ]
    assert who_did_what(db, BOTH, date(2026, 10, 5)) == []


def test_who_did_what_sorts_by_dollars_most_first(tmp_path):
    """Rows are ordered most dollars first, then by agent and role."""
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        proj = metrics.upsert_project(conn, FACTORY)
        run = metrics.upsert_run(conn, proj, "20261019-090000")
        t1 = metrics.upsert_ticket(conn, proj, "f1")
        t2 = metrics.upsert_ticket(conn, proj, "f2")
        t3 = metrics.upsert_ticket(conn, proj, "f3")
        _job(conn, run, t1, "developer", QWEN, _at(10, 19, 9), 60, cost=10.0)
        _job(conn, run, t2, "developer", OPUS, _at(10, 19, 10), 60, cost=5.0)
        _job(conn, run, t3, "lead-ticket", OPUS, _at(10, 19, 11), 60, cost=20.0)
    finally:
        conn.close()
    db = queries.connect(path)
    rows = who_did_what(db, [FACTORY], date(2026, 10, 19))
    assert len(rows) == 3
    assert rows[0].dollars == pytest.approx(20.0)
    assert rows[1].dollars == pytest.approx(5.0)
    assert rows[2].dollars == pytest.approx(0.0)
    db.close()


# --- the lead's read (f59-02, F59 D5, D7) -------------------------------------------------

READ = """# Week of 19 Oct

## The whole factory

A quiet week: 3 tickets merged.
Timeouts fell to none.

### Ideas for the factory
> Write Softfield's tickets smaller.

## softfield

Softfield merged one ticket.

## travel-companion

Travel companion's first **milestone**.

- one point

### Ideas for travel-companion
> Keep travel's tickets to one file.
> Try a second <b>idea</b>.
"""


def test_the_read_is_the_scopes_section_in_paragraphs_headings_and_quoted_ideas():
    assert [(b.kind, b.text) for b in read_blocks(READ, "The whole factory") or []] == [
        ("p", "A quiet week: 3 tickets merged. Timeouts fell to none."),
        ("h", "Ideas for the factory"),
        ("idea", "Write Softfield's tickets smaller."),
    ]
    assert [(b.kind, b.text) for b in read_blocks(READ, TRAVEL) or []] == [
        ("p", "Travel companion's first **milestone**."),
        ("li", "one point"),
        ("h", "Ideas for travel-companion"),
        ("idea", "Keep travel's tickets to one file."),
        ("idea", "Try a second <b>idea</b>."),
    ]
    assert read_blocks(READ, "nobody") is None


# --- the page (f59-02, F59 D4) ------------------------------------------------------------


def _factory_repo(tmp_path, reads=None):
    """The factory's own repo (it holds runner/loop.py and factory_dashboard/app.py, F164 D2)
    with ``reads`` (Monday's date → text) as its written reports, registered as softfield's."""
    repo = tmp_path / "softfield-repo"
    for part in ("runner/loop.py", "factory_dashboard/app.py"):
        (repo / part).parent.mkdir(parents=True, exist_ok=True)
        (repo / part).write_text("")
    folder = repo / ".softfield" / "reports"
    folder.mkdir(parents=True)
    for monday, text in (reads or {}).items():
        (folder / f"{monday}.md").write_text(text)
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    try:
        metrics.upsert_project(conn, FACTORY, repo=str(repo))
    finally:
        conn.close()


@pytest.fixture
def client(db, tmp_path):
    """The dashboard over ``db``'s weeks, with a written read for the week of 19 Oct."""
    from factory_dashboard.app import create_app

    _factory_repo(tmp_path, {"2026-10-19": READ})
    app = create_app(tmp_path / "factory-metrics.sqlite", FACTORY)
    return TestClient(app, base_url="http://127.0.0.1:8765")


def _weeks(html: str) -> list[tuple[str, str, bool]]:
    """The week select's options: (words, address, selected)."""
    select = re.findall(r'<select aria-label="Week"[^>]*>(.*?)</select>', html, re.S)
    assert len(select) == 1
    found = re.findall(r'<option value="([^"]*)"( selected)?>([^<]*)</option>', select[0])
    return [(unescape(text), unescape(href), bool(sel)) for href, sel, text in found]


def _steps(html: str) -> list[tuple[str, str]]:
    """Previous and next beside the box: (words, address)."""
    found = re.findall(r'<a class="step" href="([^"]*)">([^<]*)</a>', html)
    return [(unescape(text), unescape(href)) for href, text in found]


def _tiles(html: str) -> dict[str, tuple[str, str]]:
    """The week in numbers: each tile's (number, the week before)."""
    found = re.findall(
        r'<a class="report-tile" data-tile="([^"]+)" href="#report-[a-z]+">.*?'
        r'<b class="v">([^<]*)</b>\s*<span class="d">([^<]*)</span>',
        html,
        re.S,
    )
    return {key: (unescape(value), unescape(before)) for key, value, before in found}


def _charts(html: str) -> dict[str, dict[str, Any]]:
    found = re.findall(
        r'data-chart="(report-[a-z]+)"></div>\s*<script type="application/json">(.*?)</script>',
        html,
        re.S,
    )
    return {kind: json.loads(data) for kind, data in found}


def _label(day: date) -> str:
    return f"{day.day} {day:%b}"


def test_reports_opens_the_newest_finished_week(client):
    html = client.get("/reports").text
    finished = _mondays_since(date(2026, 9, 28))[1]
    assert f"<h1>Week of {_label(finished)}</h1>" in html
    assert [words for words, _, sel in _weeks(html) if sel] == [f"Week of {_label(finished)}"]


def test_a_mondays_date_opens_that_week_and_anything_else_is_not_found(client):
    html = client.get("/reports/2026-10-19").text
    assert "<h1>Week of 19 Oct</h1>" in html
    assert "19 to 25 Oct" in html
    assert client.get("/reports/2026-10-20").status_code == 404  # a Tuesday
    assert client.get("/reports/2026-09-21").status_code == 404  # before the first job's week
    assert client.get("/reports/not-a-date").status_code == 404


def _address(monday: date, scope: str = "") -> str:
    return f"/reports/{monday.isoformat()}?project={FACTORY}{scope}"


def test_one_select_lists_every_week_newest_first_with_the_shown_one_selected(client):
    html = client.get("/reports/2026-10-19").text
    weeks = _weeks(html)
    mondays = _mondays_since(date(2026, 9, 28))
    assert [href for _, href, _ in weeks] == [_address(m) for m in mondays]
    assert [words for words, _, _ in weeks] == [
        f"This week, so far · from {_label(mondays[0])}",
        *[
            f"Week of {_label(m)}" + (" · report" if m == date(2026, 10, 19) else "")
            for m in mondays[1:]
        ],
    ]
    assert [words for words, _, sel in weeks if sel] == ["Week of 19 Oct · report"]
    assert "read written" not in html
    assert "report-strip" not in html
    assert re.search(r'<script src="[^"]*reports\.js[^"]*">', html)


def test_previous_and_next_open_the_weeks_either_side_in_the_same_scope(client):
    scope = f"&scope={TRAVEL}"
    html = client.get(f"/reports/2026-10-19?scope={TRAVEL}").text
    assert _steps(html) == [
        ("‹ 12 Oct", _address(date(2026, 10, 12), scope)),
        ("26 Oct ›", _address(date(2026, 10, 26), scope)),
    ]
    assert all(href.endswith(scope) for _, href, _ in _weeks(html))


def test_the_oldest_week_has_no_previous_and_the_running_week_no_next(client):
    mondays = _mondays_since(date(2026, 9, 28))
    oldest = _steps(client.get("/reports/2026-09-28").text)
    assert oldest == [("5 Oct ›", _address(date(2026, 10, 5)))]
    running = _steps(client.get(f"/reports/{mondays[0].isoformat()}").text)
    assert running == [(f"‹ {_label(mondays[1])}", _address(mondays[1]))]


def test_each_tile_shows_its_number_and_the_week_befores(client):
    tiles = _tiles(client.get("/reports/2026-10-19").text)
    assert tiles["milestones"] == ("1", "1 the week before")
    assert tiles["merged"] == ("3", "3 the week before")
    assert tiles["dollars"] == ("$3.00", "$3.00 the week before")
    assert tiles["passed"] == ("67%", "2 of 3 attempts · 67% the week before")
    assert tiles["timeouts"] == ("0", "1 the week before")
    assert tiles["escalations"] == ("1", "0 the week before")
    assert tiles["savings"][1] == f"${100 * SEED:,.2f} the week before"


def test_a_rate_with_no_attempts_says_so_not_zero(client):
    tiles = _tiles(client.get("/reports/2026-10-05").text)
    assert tiles["passed"] == ("no attempts", "0% the week before")  # t-00 failed, 28 Sep
    assert _tiles(client.get("/reports/2026-10-12").text)["passed"][1] == (
        "2 of 3 attempts · no attempts the week before"
    )


def test_a_scope_shows_only_its_project_and_an_unknown_one_the_whole_factory(client):
    html = client.get(f"/reports/2026-10-19?scope={TRAVEL}").text
    tiles = _tiles(html)
    assert tiles["merged"] == ("2", "0 the week before")
    assert tiles["dollars"][0] == "$1.00"
    assert "Travel companion's first <strong>milestone</strong>." in html
    assert "A quiet week" not in html
    sel = re.search(r"<select[^>]*data-reports-project-select[^>]*>(.*?)</select>", html, re.S)
    assert sel
    opts = re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)</option>', sel[1])
    values = [o[0] for o in opts]
    texts = [o[1] for o in opts]
    assert values == ["", FACTORY, TRAVEL]
    assert texts == ["Whole factory", FACTORY, TRAVEL]
    selected = re.search(
        r"<select[^>]*data-reports-project-select[^>]*>"
        r".*?<option[^>]*value=\"([^\"]*)\"[^>]* selected",
        html,
        re.S,
    )
    assert selected
    assert selected[1] == TRAVEL
    unknown = client.get("/reports/2026-10-19?scope=nobody").text
    assert _tiles(unknown)["merged"][0] == "3"
    assert "A quiet week" in unknown


def test_the_scope_links_keep_each_other(client):
    html = client.get(f"/reports/2026-10-19?scope={TRAVEL}").text
    assert 'href="/reports/2026-10-12?project=softfield&amp;scope=travel-companion"' in html


def test_a_week_with_a_read_shows_its_ideas_as_plates_with_buttons(client):
    html = client.get("/reports/2026-10-19").text
    read = re.search(r'<section class="panel report-read".*?</section>', html, re.S)
    assert read
    assert "<p>A quiet week: 3 tickets merged. Timeouts fell to none.</p>" in read[0]
    assert "<h3>Ideas for the factory</h3>" in read[0]
    assert "Idea 1 · factory · <b>for softfield</b>" in read[0]
    assert "Write Softfield&#39;s tickets smaller." in read[0]
    assert '<span class="way" hidden>On its way' in read[0]
    buttons = re.findall(r"<button[^>]*hx-vals='([^']*)'[^>]*>([^<]*)</button>", read[0])
    vals = {label: json.loads(unescape(v)) for v, label in buttons}
    plant = vals["Plant"]
    assert plant["kind"] == "plant" and plant["project"] == FACTORY
    assert plant["value"]["ask"] is False
    assert plant["value"]["area"] == "factory"
    assert plant["value"]["from"] == "report-2026-10-19/1"
    # the plant's last line names the report, as a review's names the review (F164 D4)
    assert plant["value"]["text"] == (
        "Write Softfield's tickets smaller. From the report of the week of 19 Oct."
    )
    travel = client.get(f"/reports/2026-10-19?scope={TRAVEL}").text
    assert "Try a second &lt;b&gt;idea&lt;/b&gt;." in travel


_IDEA_READ = """# Week of 19 Oct

## The whole factory

A quiet week.

### Ideas for the factory
> Write Softfield's tickets smaller.
"""
_SOURCE = "From the report of the week of 19 Oct."  # what `idea_vals` adds to a report plant
_PLANTED = "planted .softfield/cards/f166-plans.md, queued for the lead"  # as the runner writes


def _idea_client(tmp_path, read_text=_IDEA_READ, plants=()):
    """A client over ``read_text`` as the 19 Oct read, with each ``(text, result)`` of
    ``plants`` sent from its first idea as the plate sends it (``result`` None: not done)."""
    repo = tmp_path / "softfield-repo"
    for part in ("runner/loop.py", "factory_dashboard/app.py"):
        (repo / part).parent.mkdir(parents=True, exist_ok=True)
        (repo / part).write_text("")
    folder = repo / ".softfield" / "reports"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "2026-10-19.md").write_text(read_text)
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    try:
        project_id = metrics.upsert_project(conn, FACTORY, repo=str(repo))
        for text, result in plants:
            value = {"text": text, "ask": False, "area": "factory", "from": "report-2026-10-19/1"}
            req_id = metrics.add_request(
                conn, project_id, "plant", None, json.dumps(value), _at(10, 20, 10).isoformat()
            )
            if result is not None:
                metrics.finish_request(conn, req_id, _at(10, 20, 11).isoformat(), result)
    finally:
        conn.close()
    from factory_dashboard.app import create_app

    app = create_app(tmp_path / "factory-metrics.sqlite", FACTORY)
    return TestClient(app, base_url="http://127.0.0.1:8765")


def _read_section(client: TestClient, url: str = "/reports/2026-10-19") -> str:
    read = re.search(r'<section class="panel report-read".*?</section>', client.get(url).text, re.S)
    assert read
    return read[0]


def test_a_planted_idea_links_to_its_card(client, db_path, tmp_path):
    plants = [(f"Write Softfield's tickets smaller. {_SOURCE}", _PLANTED)]
    read = _read_section(_idea_client(tmp_path, plants=plants))
    assert 'href="/planning/f166?project=' in read
    assert '<span class="k">F166</span> Planted' in read
    assert "open its thread" in read
    assert "<button" not in read
    assert "your words" not in read  # the lead's words, sent unchanged


def test_a_report_idea_planted_with_changed_words_shows_them(client, db_path, tmp_path):
    """The owner's words, tagged "your words", with the lead's line under them (F327)."""
    plants = [(f"Write Softfield's tickets smaller and clearer. {_SOURCE}", _PLANTED)]
    read = _read_section(_idea_client(tmp_path, plants=plants))
    assert " · your words" in read
    mine = "Write Softfield&#39;s tickets smaller and clearer."
    assert f'<q data-view class="mine">{mine}</q>' in read
    assert "The lead wrote: “Write Softfield&#39;s tickets smaller.”" in read


def test_an_idea_under_travel_companion_posts_to_that_project(client, db_path, tmp_path):
    travel = (
        _IDEA_READ
        + """
## travel-companion

Travel companion notes.

### Ideas for travel-companion
> Keep travel's tickets to one file.
"""
    )
    read = _read_section(_idea_client(tmp_path, travel), f"/reports/2026-10-19?scope={TRAVEL}")
    buttons = re.findall(r"<button[^>]*hx-vals='([^']*)'[^>]*>([^<]*)</button>", read)
    vals = {label: json.loads(unescape(v)) for v, label in buttons}
    plant = vals["Plant"]
    assert plant["kind"] == "plant" and plant["project"] == TRAVEL
    assert plant["value"]["area"] == "product"


def test_an_idea_on_its_way_shows_the_dashed_plate(client, db_path, tmp_path):
    plants = [(f"Write Softfield's tickets smaller. {_SOURCE}", None)]
    read = _read_section(_idea_client(tmp_path, plants=plants))
    assert "idea factory on-its-way" in read
    assert "On its way" in read
    assert "planted at the runner's next pick" in read
    assert "Plant" not in read


def _hazard(page) -> str:
    """``--hazard`` as the browser computes a colour."""
    colour: str = page.evaluate(
        "() => { const p = document.createElement('p'); p.style.color = 'var(--hazard)';"
        " document.body.append(p); const c = getComputedStyle(p).color; p.remove(); return c; }"
    )
    return colour


def _factory(page) -> str:
    """``--factory`` as the browser computes a colour."""
    colour: str = page.evaluate(
        "() => { const p = document.createElement('p'); p.style.color = 'var(--factory)';"
        " document.body.append(p); const c = getComputedStyle(p).color; p.remove(); return c; }"
    )
    return colour


def test_an_idea_on_its_way_has_a_dashed_hazard_top_edge(page, db, tmp_path):
    """An idea on its way (a plant with result None) has computed border-top-style dashed and
    border-top-color equal to ``--hazard``."""
    from factory_dashboard.app import create_app, get_now

    _factory_repo(tmp_path, {"2026-10-19": _IDEA_READ})
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    try:
        project_id = metrics.upsert_project(conn, FACTORY, repo=str(tmp_path / "softfield-repo"))
        value = {
            "text": f"Write Softfield's tickets smaller. {_SOURCE}",
            "ask": False,
            "area": "factory",
            "from": "report-2026-10-19/1",
        }
        metrics.add_request(
            conn, project_id, "plant", None, json.dumps(value), _at(10, 20, 10).isoformat()
        )
    finally:
        conn.close()
    app = create_app(tmp_path / "factory-metrics.sqlite", FACTORY)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    open_page(page, client, "/reports/2026-10-19")
    plate = page.locator(".report-read .idea.factory").first
    style = plate.evaluate("el => getComputedStyle(el)")
    assert style["borderTopStyle"] == "dashed"
    assert style["borderTopColor"] == _hazard(page)


def test_an_idea_at_rest_has_a_factory_left_edge_and_switches_to_hazard(page, db, tmp_path):
    """An idea at rest has a border-left-width of 4px and a border-left-color equal to
    ``--factory``; after a click on its Fast lane switch, border-top-color equals ``--hazard``
    and border-left-color still equals ``--factory``."""
    from factory_dashboard.app import create_app, get_now

    _factory_repo(tmp_path, {"2026-10-19": _IDEA_READ})
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    try:
        project_id = metrics.upsert_project(conn, FACTORY, repo=str(tmp_path / "softfield-repo"))
        value = {
            "text": f"Write Softfield's tickets smaller. {_SOURCE}",
            "ask": False,
            "area": "factory",
            "from": "report-2026-10-19/1",
        }
        req_id = metrics.add_request(
            conn, project_id, "plant", None, json.dumps(value), _at(10, 20, 10).isoformat()
        )
        metrics.finish_request(conn, req_id, _at(10, 20, 11).isoformat(), "planted")
    finally:
        conn.close()
    app = create_app(tmp_path / "factory-metrics.sqlite", FACTORY)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    open_page(page, client, "/reports/2026-10-19")
    plate = page.locator(".report-read .idea.factory").first
    style = plate.evaluate("el => getComputedStyle(el)")
    assert int(style["borderLeftWidth"].removesuffix("px")) == 4
    assert style["borderLeftColor"] == _factory(page)
    plate.locator("[data-lane]").click()
    style = plate.evaluate("el => getComputedStyle(el)")
    assert style["borderTopColor"] == _hazard(page)
    assert style["borderLeftColor"] == _factory(page)


_MEMORY_READ = """# Week of 19 Oct

## The whole factory

A quiet week.

### Ideas for the factory
> Write Softfield's tickets smaller.

### Memory
> Change (you): Check pages on a phone → Check pages on a phone, then wide
> Forget (engineering): Prefer tabs

## travel-companion

Notes.

> Remember (travel-companion): keep one file per ticket
"""


def _memory_plates(html: str) -> list[tuple[str, str]]:
    """Each memory plate's (id, tag in plain words)."""
    return [
        (key, unescape(re.sub(r"<[^>]+>", "", tag)))
        for key, tag in re.findall(
            r'<div class="idea memory[^"]*"[^>]*id="memory-([\w.-]+)"[^>]*>\s*'
            r'<span class="tag">(.*?)</span>\s*(?=<span|<q|<div class="mem-lines")',
            html,
            re.S,
        )
    ]


def test_a_memory_line_in_the_read_is_a_memory_plate_not_a_quote_or_an_idea(
    client, db_path, tmp_path, monkeypatch
):
    """f180-08: drawn where it stands, with the ids ``memory.waiting`` gives the same file."""
    machine = tmp_path / "machine"
    machine.mkdir()
    (machine / "factory.toml").write_text(MACHINE.read_text(encoding="utf-8"), encoding="utf-8")
    (machine / "owner.md").write_text("- Check pages on a phone\n", encoding="utf-8")
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(machine / "factory.toml"))
    read = _read_section(_idea_client(tmp_path, _MEMORY_READ))
    assert [key for key, _ in _memory_plates(read)] == [
        "report-2026-10-19-r1",
        "report-2026-10-19-r2",
    ]
    assert _memory_plates(read)[0][1] == "Change · you · owner.md"
    assert '<span class="words old">Check pages on a <del>phone</del></span>' in read
    assert '<q class="words">Check pages on a <ins>phone, then wide</ins></q>' in read
    assert "Idea 1" in read and "Idea 2" not in read
    assert read.index("<h3>Memory</h3>") < read.index("memory-report-2026-10-19-r1")
    vals = [json.loads(unescape(v)) for v in re.findall(r"hx-vals='([^']*)'", read)]
    keep = next(v for v in vals if v["kind"] == "remember")
    assert keep["subject"] == "report-2026-10-19/r1" and keep["project"] == FACTORY
    # On a report the "from …" is plain words, not a link
    first_plate = re.search(
        r'<div class="idea memory[^"]*"[^>]*id="memory-report-2026-10-19-r1"[^>]*>'
        r'(.*?)<span class="way"',
        read,
        re.S,
    )
    assert first_plate, "first memory plate not found"
    from_span = re.search(r'<span class="from">(.*?)</span>', first_plate[1], re.S)
    assert from_span, "from span not found"
    assert "<a href=" not in from_span[1], "from should not be a link on a report"


def test_a_scopes_memory_lines_keep_their_numbers_across_the_file(client, db_path, tmp_path):
    read = _read_section(
        _idea_client(tmp_path, _MEMORY_READ), f"/reports/2026-10-19?scope={TRAVEL}"
    )
    assert [key for key, _ in _memory_plates(read)] == ["report-2026-10-19-r3"]


def test_a_reports_memory_line_waits_on_the_memory_page(client, db_path, tmp_path):
    html = _idea_client(tmp_path, _MEMORY_READ).get("/memory").text
    assert [key for key, _ in _memory_plates(html)] == [
        "report-2026-10-19-r1",
        "report-2026-10-19-r2",
        "report-2026-10-19-r3",
    ]
    # On the Memory page the "from …" still links to /reports/<day>
    first_plate = re.search(
        r'<div class="idea memory[^"]*"[^>]*id="memory-report-2026-10-19-r1"[^>]*>'
        r'(.*?)<span class="way"',
        html,
        re.S,
    )
    assert first_plate, "first memory plate not found"
    from_span = re.search(r'<span class="from">(.*?)</span>', first_plate[1], re.S)
    assert from_span, "from span not found"
    assert "<a href=" in from_span[1], "from should be a link on the Memory page"
    assert "/reports/2026-10-19" in from_span[1]


# --- the report reads in a minute (F59 D15) ---------------------------------------------------

_SHORT_READ = """## The whole factory

### In short
- A good week: **130** merged (119).
- Claude's limit ran out on Thursday.

### What changed
- Merged 130 (119).
- Savings $1.69 (-$31.48).

### What went wrong
- 10 timeouts (12).

### Ideas for the factory
> Write Softfield's tickets smaller.

### Memory
> Forget (engineering): Prefer tabs
"""


def _folds(read: str) -> list[tuple[str, str]]:
    """Each folded section's (summary in plain words, what it holds)."""
    found = re.findall(
        r'<details class="fold">\s*<summary>(.*?)</summary>(.*?)</details>', read, re.S
    )
    return [(unescape(re.sub(r"<[^>]+>", "", summary)), body) for summary, body in found]


def test_a_report_in_short_shows_it_open_and_folds_its_other_sections(client, db_path, tmp_path):
    read = _read_section(_idea_client(tmp_path, _SHORT_READ))
    short = re.search(r'<ul class="short">(.*?)</ul>', read, re.S)
    assert short
    assert re.findall(r"<li>(.*?)</li>", short[1]) == [
        "A good week: <strong>130</strong> merged (119).",
        "Claude's limit ran out on Thursday.",
    ]
    assert "<details" not in read[: short.end()]  # open: nothing folds it
    folds = _folds(read)
    assert [summary for summary, _ in folds] == ["What changed · 2", "What went wrong · 1"]
    assert "<li>Merged 130 (119).</li>" in folds[0][1]
    assert "<li>10 timeouts (12).</li>" in folds[1][1]
    assert "open>" not in read
    # the ideas and Memory are not folded, and their plates show as before
    outside = re.sub(r"<details.*?</details>", "", read, flags=re.S)
    assert "<h3>Ideas for the factory</h3>" in outside and "<h3>Memory</h3>" in outside
    assert "Idea 1 · factory" in outside
    assert [key for key, _ in _memory_plates(outside)] == ["report-2026-10-19-r1"]


def test_a_report_without_in_short_shows_whole(client, db_path, tmp_path):
    """A report written before F59 D15, as the week of 7 Dec's was."""
    old = """## The whole factory

**What changed.** A good week.

**What went wrong.**
- **Timeouts: 10**.
  - two of them after a direction

### Ideas for the factory
> Write Softfield's tickets smaller.
"""
    read = _read_section(_idea_client(tmp_path, old))
    # the idea plate has a fold of its own (F357), so only the report's folds are looked for
    assert '<details class="fold"' not in read and 'class="short"' not in read
    assert "<p><strong>What changed.</strong> A good week.</p>" in read
    assert "<li><strong>Timeouts: 10</strong>.</li>" in read
    assert "<li>two of them after a direction</li>" in read
    assert "<h3>Ideas for the factory</h3>" in read and "Idea 1 · factory" in read


def test_the_panel_is_titled_the_leads_report(client):
    read = _read_section(client)
    assert "<h2>The lead's report <" in read


def test_a_week_without_a_read_says_missing(client):
    html = client.get("/reports/2026-10-12").text
    assert "No read for this week: numbers only" in html
    assert '<blockquote class="idea">' not in html


def test_a_scope_with_no_section_in_the_read_says_so(client, db, tmp_path):
    path = tmp_path / "softfield-repo" / ".softfield" / "reports" / "2026-10-19.md"
    path.write_text("## The whole factory\n\nOnly the factory.\n")
    html = client.get(f"/reports/2026-10-19?scope={TRAVEL}").text
    assert f"No read for {TRAVEL} this week: numbers only" in html


# --- each tile's line over the weeks (f59-08, F59 D12) -----------------------------------


def _lines(html: str) -> dict[str, dict[str, Any]]:
    """Each tile's drawn line: its ``runs`` of points between gaps, the square's place ``at``,
    and whether that square is ``hollow`` (no number in the shown week)."""
    found: dict[str, dict[str, Any]] = {}
    for tile in re.split(r'<a class="report-tile" ', html)[1:]:
        key = re.match(r'data-tile="([^"]+)"', tile)
        svg = re.search(r'<svg class="spark".*?</svg>\s*<rect[^>]*>\s*</svg>', tile, re.S)
        assert key and svg, tile[:80]
        square = re.search(r'<rect class="spark-here( hollow)?" x="([\d.]+)%" y="([\d.]+)"', svg[0])
        assert square
        found[key[1]] = {
            "runs": [
                [tuple(map(float, p.split(","))) for p in points.split()]
                for points in re.findall(r'<polyline class="spark-line" points="([^"]*)"', svg[0])
            ],
            "at": (float(square[2]), float(square[3])),
            "hollow": bool(square[1]),
        }
    return found


@pytest.mark.parametrize("scope", ["", f"?scope={FACTORY}"])
@pytest.mark.parametrize("monday", [date(2026, 10, 19), date(2026, 9, 28)])
def test_every_tile_draws_the_select_boxs_weeks_with_the_shown_one_marked(client, scope, monday):
    """softfield's own first job is two weeks after the first of the select box's weeks."""
    html = client.get(f"/reports/{monday.isoformat()}{scope}").text
    lines = _lines(html)
    assert list(lines) == list(_tiles(html))
    shown = [selected for _, _, selected in _weeks(html)][::-1].index(True)
    for key in ("milestones", "merged", "dollars", "timeouts", "escalations", "savings"):
        (run,) = lines[key]["runs"]
        assert len(run) == len(_weeks(html)), key
        assert [x for x, _ in run] == sorted({x for x, _ in run})
        assert lines[key]["at"] == run[shown], key
        assert not lines[key]["hollow"]
    # every tile's square stands over the same week, one with no number too
    assert {line["at"][0] for line in lines.values()} == {lines["merged"]["at"][0]}


def test_a_tiles_line_follows_its_number(client):
    (run,) = _lines(client.get("/reports/2026-10-19").text)["milestones"]["runs"]
    low, high = 26.0, 4.0  # the drawing's y runs down: 0 milestones, then 1
    assert [y for _, y in run][:5] == [low, low, high, high, low]


def test_a_week_with_no_attempt_is_a_gap_in_the_pass_rate_not_a_zero(client):
    line = _lines(client.get("/reports/2026-10-19").text)["passed"]
    alone, pair = line["runs"]  # 28 Sep (0%), a gap on 5 Oct, then 12 and 19 Oct (67%)
    assert {y for _, y in alone} == {26.0}
    assert [y for _, y in pair] == [4.0, 4.0]
    assert line["at"] == pair[1] and not line["hollow"]
    empty = _lines(client.get("/reports/2026-10-05").text)["passed"]
    assert empty["runs"] == line["runs"]
    assert empty["hollow"]
    assert alone[-1][0] < empty["at"][0] < pair[0][0]


def test_your_time_is_a_gap_before_the_first_press(owner_client):
    lines = _lines(owner_client.get("/reports/2026-10-19").text)
    (hours,) = lines["owner-hours"]["runs"]
    assert hours[0][0] == lines["passed"]["runs"][1][0][0]  # from the week of 12 Oct
    (waited,) = lines["owner-waited"]["runs"]  # nothing was resolved after 19 Oct
    assert [y for _, y in waited] == [pytest.approx(26 - 22 * 2 / 3, abs=0.1), 4.0]


def test_a_number_below_zero_draws_below_the_zero_line():
    weeks = [Week(date(2026, 10, 5) + timedelta(7 * n), savings=s) for n, s in enumerate((-10, 10))]
    line = tile_lines(weeks, weeks[1])["savings"]
    assert line.zero == 15
    assert [p.split(",")[1] for p in line.runs[0].split()] == ["26.0", "4.0"]


def test_the_key_says_what_the_square_and_the_line_are(client):
    html = client.get(f"/reports/2026-10-19?scope={FACTORY}").text
    key = re.search(r'<p class="spark-key">(.*?)</p>', html, re.S)
    assert key
    words = " ".join(unescape(re.sub(r"<[^>]+>", "", key[1])).split())
    assert words.startswith("this week · every week since 28 Sep, oldest on the left")


def test_the_lines_have_their_colours_and_a_square_that_stays_square(page, owner_client):
    page.set_viewport_size(PHONE)
    open_page(page, owner_client, "/reports/2026-10-19")
    drawn = page.evaluate(
        """() => {
          const probe = document.body.appendChild(document.createElement('i'));
          const names = {};
          for (const n of ['--ink-2', '--opus', '--qwen', '--owner', '--hazard']) {
            probe.style.color = `var(${n})`;
            names[n] = getComputedStyle(probe).color;
          }
          return {names, tiles: [...document.querySelectorAll('.report-tile')].map((t) => {
            const here = t.querySelector('.spark-here'), line = t.querySelector('.spark-line');
            const box = here.getBoundingClientRect();
            const svg = t.querySelector('.spark').getBoundingClientRect();
            return {key: t.dataset.tile, line: getComputedStyle(line).stroke,
              here: getComputedStyle(here).fill, w: box.width, h: box.height,
              inside: box.left >= svg.left && box.right <= svg.right
                && box.top >= svg.top && box.bottom <= svg.bottom};
          })};
        }"""
    )
    names = drawn["names"]
    colours = {"dollars": "--opus", "passed": "--qwen"}
    colours |= {"owner-hours": "--owner", "owner-waited": "--owner"}
    assert len(drawn["tiles"]) == 9
    for tile in drawn["tiles"]:
        assert tile["line"] == names[colours.get(tile["key"], "--ink-2")], tile["key"]
        assert tile["here"] == names["--hazard"]
        assert tile["w"] == pytest.approx(tile["h"], abs=0.1)
        assert tile["inside"], tile["key"]


def test_the_graphs_the_lines_repeat_are_gone():
    from factory_dashboard import app

    drawers = (Path(app.__file__).parent / "static" / "charts.js").read_text()
    assert "report-roles" in drawers and "report-hours" in drawers
    assert "report-pass" not in drawers and "report-spend" not in drawers


GRAPHS = [  # Week by week's, in the page's order (F59 D19)
    "report-finished",
    "report-dollars",
    "report-roles",
    "report-attempts",
    "report-trouble",
    "report-savings",
    "report-hours",
    "report-owner",
]
OVER_WEEKS = [kind for kind in GRAPHS if kind != "report-roles"]  # that one is the shown week's


def test_the_graphs_carry_every_week_and_name_their_colours(client):
    html = client.get("/reports/2026-10-19").text
    assert "report-pass" not in html and "report-spend" not in html
    charts = _charts(html)
    assert list(charts) == GRAPHS
    labels = [_label(m) for m in _mondays_since(date(2026, 9, 28))[::-1]]
    assert all(charts[kind]["labels"] == labels for kind in OVER_WEEKS)
    at = labels.index("19 Oct")
    assert all(charts[kind]["shown"] == at for kind in OVER_WEEKS)
    assert charts["report-roles"] == {"rows": [["Escalations", 2.0], ["Lead tickets", 1.0]]}
    assert charts["report-hours"]["local"][at] == pytest.approx(round(70 / 60, 1))
    assert charts["report-hours"]["claude"][at] == pytest.approx(1.0)
    # each graph's colours are named beside it, from the existing tokens only
    keys = re.findall(r'data-chart="(report-[a-z]+)".*?<div class="key">(.*?)</div>', html, re.S)
    named = {
        kind: re.findall(r'<i class="swatch ([a-z0-9 -]+)"></i>([^<]+)</span>', unescape(key))
        for kind, key in keys
    }
    assert named == {
        "report-finished": [("ink", "Tickets merged"), ("line fg", "Milestones done")],
        "report-dollars": [
            ("opus", "Planning replies"),
            ("opus s2", "Lead tickets"),
            ("opus s3", "Reviews"),
            ("opus s4", "Everything else"),
        ],
        "report-attempts": [("qwen", "Passed"), ("rule", "Not passed")],
        "report-trouble": [("ink", "Timeouts"), ("line opus", "Escalations")],
        "report-savings": [("ink", "Net dollars; below zero, delegating cost more than it saved")],
        "report-owner": [
            ("owner", "Your hours"),
            ("line muted", "Hours an item waited for you (median)"),
        ],
        "report-roles": [("opus", "Claude's dollars (API-equivalent)")],
        "report-hours": [
            ("qwen", "Local and other free agents"),
            ("opus", "Claude"),
            ("owner", "You, on the dashboard"),
        ],
    }


def test_a_scope_s_graphs_carry_its_own_weeks(client):
    charts = _charts(client.get(f"/reports/2026-10-19?scope={FACTORY}").text)
    labels = [_label(m) for m in _mondays_since(date(2026, 10, 12))[::-1]]
    assert list(charts) == GRAPHS
    assert all(charts[kind]["labels"] == labels for kind in OVER_WEEKS)
    # a week before the project's first is on no graph, so nothing is marked or said to be
    before = client.get(f"/reports/2026-10-05?scope={FACTORY}").text
    assert all(_charts(before)[kind]["shown"] is None for kind in OVER_WEEKS)
    assert "marks the week shown" not in before


@pytest.mark.parametrize("scope", ["", f"?scope={FACTORY}"])
def test_each_graphs_numbers_are_the_tiles_numbers_of_that_week(owner_client, scope):
    """F59 D19: read each week's page and hold its tiles against the one week on the graphs."""
    charts = _charts(owner_client.get(f"/reports/2026-10-19{scope}").text)
    dollars, attempts = charts["report-dollars"], charts["report-attempts"]
    owner = charts["report-owner"]
    first = date(2026, 10, 12) if scope else date(2026, 9, 28)
    for at, monday in enumerate(_mondays_since(first)[::-1][:5]):
        page = _tiles(owner_client.get(f"/reports/{monday.isoformat()}{scope}").text)
        said = {key: value for key, (value, _) in page.items()}
        assert said["merged"] == str(charts["report-finished"]["merged"][at])
        assert said["milestones"] == str(charts["report-finished"]["milestones"][at])
        assert said["timeouts"] == str(charts["report-trouble"]["timeouts"][at])
        assert said["escalations"] == str(charts["report-trouble"]["escalations"][at])
        assert said["dollars"] == usd(dollars["total"][at])
        kinds = sum(dollars[kind][at] for kind in ("planning", "lead", "review", "other"))
        assert kinds == pytest.approx(dollars["total"][at])
        assert said["savings"] == usd(charts["report-savings"]["savings"][at])
        rate, passed, failed = (attempts[k][at] for k in ("rate", "passed", "failed"))
        if rate is None:
            assert said["passed"] == "no attempts"
            assert passed == failed == 0
        else:
            assert said["passed"] == f"{rate}%"
            assert f"{passed} of {passed + failed} attempts" in page["passed"][1]
        hours, waited = owner["hours"][at], owner["waited"][at]
        assert said["owner-hours"] == ("not recorded" if hours is None else f"{hours:.1f} h")
        nothing = "not recorded" if hours is None else "nothing waited"
        assert said["owner-waited"] == (nothing if waited is None else f"{waited:.1f} h")


def test_claudes_dollars_split_by_kind_of_job():
    dollars = {"planner": 4.0, "lead-ticket": 3.0, "review": 2.0, "checkpoint": 1.0, "report": 0.5}
    shown = Week(date(2026, 10, 19), dollars=dollars)
    found = charts([shown], shown)["report-dollars"]
    kinds = [found[kind] for kind in ("planning", "lead", "review", "other", "total")]
    assert kinds == [[4.0], [3.0], [2.0], [1.5], [10.5]]


def test_week_by_week_says_how_to_read_a_graph(client):
    html = client.get("/reports/2026-10-19").text
    panel = re.search(r'<section class="panel report-weeks">(.*?)</section>', html, re.S)
    assert panel
    assert "Week by week Whole factory · every week since 28 Sep" in _words(panel[1])
    assert "The dashed yellow line marks the week shown." in _words(panel[1])


DRAWN = "() => document.querySelectorAll('[data-chart][data-drawn]').length === 8"


def _spot(page, kind: str, week: int) -> tuple[float, float]:
    """The middle of ``week``'s column on a graph, on the screen, scrolled into view."""
    found = page.evaluate(
        """([kind, week]) => {
          const el = document.querySelector(`[data-chart="${kind}"]`);
          el.scrollIntoView({block: 'center', behavior: 'instant'});
          const box = el.getBoundingClientRect();
          return [box.left + el._chart.convertToPixel({xAxisIndex: 0}, week),
            box.top + box.height / 2];
        }""",
        [kind, week],
    )
    return found[0], found[1]


def _box(page, kind: str, week: str) -> list[str]:
    """The lines of a graph's box once it reads ``week``, checked to lie inside the graph."""
    page.wait_for_function(
        """([kind, week]) => {
          const tip = document.querySelector(`[data-chart="${kind}"]`).lastElementChild;
          return tip.innerText.startsWith(`Week of ${week}`)
            && getComputedStyle(tip).visibility === 'visible';
        }""",
        arg=[kind, week],
    )
    text: str = page.evaluate(
        "(kind) => document.querySelector(`[data-chart='${kind}']`).lastElementChild.innerText",
        kind,
    )
    return [line.strip() for line in text.splitlines()]


def test_hovering_a_week_reads_its_date_and_numbers(page, owner_client):
    page.set_viewport_size(DISPLAY)
    open_page(page, owner_client, "/reports/2026-10-19")
    page.wait_for_function(DRAWN)
    page.evaluate("() => document.fonts.ready")

    def read(kind: str, week: int, label: str) -> list[str]:
        page.mouse.move(*_spot(page, kind, week))
        lines = _box(page, kind, label)
        assert lines[0] == f"Week of {label}"
        return lines[1:]

    assert read("report-finished", 3, "19 Oct") == ["Tickets merged: 3", "Milestones done: 1"]
    assert read("report-dollars", 3, "19 Oct") == [
        "Planning replies: $0.00",
        "Lead tickets: $1.00",
        "Reviews: $0.00",
        "Everything else: $2.00",
        "Total: $3.00",
    ]
    assert read("report-attempts", 3, "19 Oct") == [
        "Passed: 2 attempts",
        "Not passed: 1 attempt",
        "Pass rate: 67%",
    ]
    assert read("report-attempts", 1, "5 Oct") == ["no attempts"]
    assert read("report-trouble", 2, "12 Oct") == ["Timeouts: 1", "Escalations: 0"]
    saved = _charts(owner_client.get("/reports/2026-10-19").text)["report-savings"]["savings"]
    assert read("report-savings", 2, "12 Oct") == [f"Saved: {usd(saved[2])}"]
    assert read("report-hours", 1, "5 Oct")[-1] == "You: not recorded"
    assert read("report-hours", 3, "19 Oct")[-1] == "You: 1.5 h"
    assert read("report-owner", 1, "5 Oct") == [
        "Your hours: not recorded",
        "Waited for you: not recorded",
    ]
    assert read("report-owner", 3, "19 Oct") == ["Your hours: 1.5 h", "Waited for you: 3.0 h"]
    assert read("report-owner", 4, "26 Oct") == [
        "Your hours: 0.0 h",
        "Waited for you: nothing waited",
    ]


@pytest.fixture
def phone(browser):
    """A page on a touch screen of a phone's size."""
    context = browser.new_context(viewport=PHONE, has_touch=True, is_mobile=True)
    yield context.new_page()
    context.close()


def test_on_a_phone_a_tap_reads_a_week_and_nothing_scrolls_sideways(phone, owner_client):
    open_page(phone, owner_client, "/reports/2026-10-19")
    phone.wait_for_function(DRAWN)
    phone.evaluate("() => document.fonts.ready")
    for kind in OVER_WEEKS:
        for at, label in ((0, "28 Sep"), (3, "19 Oct")):
            phone.touchscreen.tap(*_spot(phone, kind, at))
            assert _box(phone, kind, label)[0] == f"Week of {label}"
            assert phone.evaluate(
                """(kind) => {
                  const el = document.querySelector(`[data-chart="${kind}"]`);
                  const tip = el.lastElementChild.getBoundingClientRect();
                  const box = el.getBoundingClientRect();
                  return tip.left >= box.left - 1 && tip.right <= box.right + 1
                    && document.documentElement.scrollWidth <= innerWidth;
                }""",
                kind,
            ), kind


@pytest.mark.parametrize("theme", ["dark", "light"])
def test_every_graph_over_the_weeks_marks_the_shown_week(page, owner_client, theme):
    page.set_viewport_size(DISPLAY)
    page.emulate_media(color_scheme="light" if theme == "dark" else "dark")
    for monday, at in (("2026-10-19", 3), ("2026-10-05", 1)):  # an older week too
        open_page(page, owner_client, f"/reports/{monday}")
        page.wait_for_function(DRAWN)
        # the other theme first, so the lines read here are the redrawn ones
        page.evaluate(
            """(theme) => {
              document.documentElement.setAttribute('data-theme', theme);
              document.dispatchEvent(new Event('themechange'));
            }""",
            theme,
        )
        marked = page.evaluate(
            """(at) => {
              const css = getComputedStyle(document.documentElement);
              const hazard = css.getPropertyValue('--hazard').trim();
              return [...document.querySelectorAll('[data-chart]')].map((el) => {
                const lines = [...el.querySelectorAll(`path[stroke="${hazard}"]`)];
                const off = lines.map((p) => {
                  const box = p.getBoundingClientRect();
                  return Math.abs((box.left + box.right) / 2 - el.getBoundingClientRect().left
                    - el._chart.convertToPixel({xAxisIndex: 0}, at));
                });
                return [el.dataset.chart, lines.map((p) => p.hasAttribute('stroke-dasharray')),
                  Math.max(0, ...off)];
              });
            }""",
            at,
        )
        for kind, dashed, off in marked:
            assert dashed == ([] if kind == "report-roles" else [True]), kind
            assert off <= 1.5, kind


@pytest.mark.parametrize("size", [PHONE, DISPLAY])
def test_a_tile_brings_its_graph_into_view_under_the_top_bar(page, owner_client, size):
    page.set_viewport_size(size)
    open_page(page, owner_client, "/reports/2026-10-19")
    page.wait_for_function(DRAWN)
    page.evaluate("() => document.fonts.ready")
    tiles = page.locator("a.report-tile")
    goes = {
        "milestones": "report-finished",
        "merged": "report-finished",
        "dollars": "report-dollars",
        "passed": "report-attempts",
        "timeouts": "report-trouble",
        "escalations": "report-trouble",
        "savings": "report-savings",
        "owner-hours": "report-owner",
        "owner-waited": "report-owner",
    }
    assert tiles.count() == len(goes)
    for key, kind in goes.items():
        page.click(f'[data-tile="{key}"]')
        assert page.url.endswith(f"#{kind}")
        seen = page.evaluate(
            """(kind) => {
              const box = document.getElementById(kind).getBoundingClientRect();
              const chart = document.querySelector(`[data-chart="${kind}"]`);
              return {top: box.top, bar: document.querySelector('header.bar').offsetHeight,
                foot: chart.getBoundingClientRect().bottom, screen: innerHeight,
                high: chart.clientHeight};
            }""",
            kind,
        )
        assert seen["top"] >= seen["bar"], (key, seen)
        assert seen["foot"] <= seen["screen"], (key, seen)
        assert seen["high"] == 250


def test_who_did_what_is_a_table_of_the_week(client):
    html = client.get("/reports/2026-10-19").text
    table = re.search(r'<section class="panel report-who".*?</section>', html, re.S)
    assert table
    rows = re.findall(r"<tr><td class=\"mono\">([^<]*)</td><td>([^<]*)</td>", table[0])
    assert rows == [(OPUS, "escalation"), (OPUS, "lead ticket"), (QWEN, "developer")]
    assert 'class="scroll"' in table[0]


def test_the_reports_tab_comes_after_memory(client):
    html = client.get("/reports").text
    tabs = re.search(r'<div class="more-panel">(.*?)</details>', html, re.S)
    assert tabs
    names = re.findall(r"<b>([^<]*)</b>", tabs[1])
    assert names[names.index("Memory") + 1] == "Reports"  # F412 D1
    assert re.search(r'<a data-i="\d+" href="/reports\?[^"]*" aria-current="page">', tabs[1])
    crumbs = re.search(r'<nav class="crumbs"[^>]*>(.*?)</nav>', html, re.S)
    assert crumbs
    assert "The whole factory" in crumbs[1]


def test_on_a_phone_only_the_table_scroll_sideways(page, client):
    page.set_viewport_size(PHONE)
    open_page(page, client, f"/reports/2026-10-19?scope={TRAVEL}")
    page.wait_for_function(
        "() => document.querySelectorAll('[data-chart][data-drawn]').length === 8"
    )
    page.evaluate("() => document.fonts.ready")
    assert layout_problems(page) == []
    scrollers = page.evaluate(
        """() => [...document.querySelectorAll('main *')]
          .filter((el) => ['auto', 'scroll'].includes(getComputedStyle(el).overflowX)
            && el.scrollWidth > el.clientWidth + 1)
          .map((el) => el.className)"""
    )
    assert set(scrollers) <= {"scroll"}


def test_who_did_what_shows_dollars_most_first(page, client):
    page.set_viewport_size(PHONE)
    open_page(page, client, "/reports/2026-10-19")
    page.wait_for_function(
        "() => document.querySelectorAll('[data-chart][data-drawn]').length === 8"
    )
    page.evaluate("() => document.fonts.ready")
    agents = page.evaluate(
        """() => [...document.querySelectorAll('#who tbody tr')]
          .map((r) => r.querySelector('td.mono').textContent)"""
    )
    assert agents == [OPUS, OPUS, QWEN]
    note = page.evaluate("() => document.querySelector('.report-who .sorted-by').textContent")
    assert "dollars" in note.lower()
    assert "most first" in note.lower()


def test_tapping_a_heading_sorts_by_it(page, client):
    page.set_viewport_size(PHONE)
    open_page(page, client, "/reports/2026-10-19")
    page.wait_for_function(
        "() => document.querySelectorAll('[data-chart][data-drawn]').length === 8"
    )
    page.evaluate("() => document.fonts.ready")
    who_exists = page.evaluate("() => document.getElementById('who') !== null")
    assert who_exists, "#who table should exist"
    note_before = page.evaluate(
        "() => document.querySelector('.report-who .sorted-by').textContent"
    )
    assert "dollars" in note_before.lower()
    # Click the Jobs column header (index 2)
    page.click("#who thead th:nth-child(3) button")
    # Verify the sort changed: aria-sort on Jobs, arrow ▼, rows reordered
    assert page.locator("#who thead th:nth-child(3)").get_attribute("aria-sort") == "descending"
    arrow = page.evaluate(
        "() => getComputedStyle(document.querySelector('#who thead th:nth-child(3) button'), "
        "'::after').content"
    )
    assert arrow == '" ▼"'
    agents = page.evaluate(
        """() => [...document.querySelectorAll('#who tbody tr')]
          .map((r) => r.querySelector('td.mono').textContent)"""
    )
    assert agents == [QWEN, OPUS, OPUS]
    note = page.evaluate("() => document.querySelector('.report-who .sorted-by').textContent")
    assert "jobs" in note.lower()
    assert "most first" in note.lower()


def test_tapping_again_flips_the_order(page, client):
    page.set_viewport_size(PHONE)
    open_page(page, client, "/reports/2026-10-19")
    page.wait_for_function(
        "() => document.querySelectorAll('[data-chart][data-drawn]').length === 8"
    )
    page.evaluate("() => document.fonts.ready")
    # Click once: sort by jobs, most first (▼)
    page.click("#who thead th:nth-child(3) button")
    arrow1 = page.evaluate(
        "() => getComputedStyle(document.querySelector('#who thead th:nth-child(3) button'), "
        "'::after').content"
    )
    assert arrow1 == '" \u25bc"'
    assert page.locator("#who thead th:nth-child(3)").get_attribute("aria-sort") == "descending"
    agents = page.evaluate(
        """() => [...document.querySelectorAll('#who tbody tr')]
          .map((r) => r.querySelector('td.mono').textContent)"""
    )
    assert agents == [QWEN, OPUS, OPUS]
    note = page.evaluate("() => document.querySelector('.report-who .sorted-by').textContent")
    assert "jobs" in note.lower()
    assert "most first" in note.lower()
    # Click again: flip to least first (▲)
    page.click("#who thead th:nth-child(3) button")
    arrow2 = page.evaluate(
        "() => getComputedStyle(document.querySelector('#who thead th:nth-child(3) button'), "
        "'::after').content"
    )
    assert arrow2 == '" ▲"'
    assert page.locator("#who thead th:nth-child(3)").get_attribute("aria-sort") == "ascending"
    agents = page.evaluate(
        """() => [...document.querySelectorAll('#who tbody tr')]
          .map((r) => r.querySelector('td.mono').textContent)"""
    )
    assert agents == [OPUS, OPUS, QWEN]
    note = page.evaluate("() => document.querySelector('.report-who .sorted-by').textContent")
    assert "least first" in note.lower()


def test_pressing_agent_sorts_a_to_z(page, client):
    page.set_viewport_size(PHONE)
    open_page(page, client, "/reports/2026-10-19")
    page.wait_for_function(
        "() => document.querySelectorAll('[data-chart][data-drawn]').length === 8"
    )
    page.evaluate("() => document.fonts.ready")
    # Click Agent column header (index 0)
    page.click("#who thead th:nth-child(1) button")
    # Verify the sort changed: aria-sort on Agent, rows A to Z
    assert page.locator("#who thead th:nth-child(1)").get_attribute("aria-sort") == "ascending"
    agents = page.evaluate(
        """() => [...document.querySelectorAll('#who tbody tr')]
          .map((r) => r.querySelector('td.mono').textContent)"""
    )
    assert agents == [OPUS, OPUS, QWEN]
    note = page.evaluate("() => document.querySelector('.report-who .sorted-by').textContent")
    assert "agent" in note.lower()
    assert "a to z" in note.lower()
    # Click again: flip to Z to A
    page.click("#who thead th:nth-child(1) button")
    assert page.locator("#who thead th:nth-child(1)").get_attribute("aria-sort") == "descending"
    agents = page.evaluate(
        """() => [...document.querySelectorAll('#who tbody tr')]
          .map((r) => r.querySelector('td.mono').textContent)"""
    )
    assert agents == [QWEN, OPUS, OPUS]
    note = page.evaluate("() => document.querySelector('.report-who .sorted-by').textContent")
    assert "z to a" in note.lower()


def test_changing_the_week_select_navigates(page, client):
    page.set_viewport_size(PHONE)
    open_page(page, client, "/reports/2026-10-19?project=travel-companion")
    page.wait_for_function(
        "() => document.querySelectorAll('[data-chart][data-drawn]').length === 8"
    )
    page.evaluate("() => document.fonts.ready")
    options = page.evaluate(
        """() => [...document.querySelectorAll('[data-reports-week-select] option')]
          .map((o) => o.value)"""
    )
    assert len(options) > 1
    target = options[1]
    with page.expect_navigation():
        page.select_option("[data-reports-week-select]", target)
    page.wait_for_function(
        "() => document.querySelectorAll('[data-chart][data-drawn]').length === 8"
    )
    assert target in page.url
    assert "project=travel-companion" in page.url
    select_value = page.evaluate("() => document.querySelector('[data-reports-week-select]').value")
    assert select_value == target


# --- the owner's time on the page (f86-02, F86 D6) ---------------------------------------


def _pair(project, kind, subject, hour, gap):
    """Two presses on 20 Oct, ``gap`` minutes apart from ``hour``: one sitting of 5 + ``gap``."""
    return [
        (project, kind, subject, _at(10, 20, hour)),
        (project, kind, subject, _at(10, 20, hour, gap)),
    ]


# The week of 19 Oct, each sitting an hour apart: f158 24 min, travel-companion's F1 18,
# f172 13, Planting 11, softfield's F1 9, Steering the line 7 (a pause, then a resume), then
# f200 and f201 at 5 each: 92 min, 8 sittings on one day. The week of 12 Oct: one press, 5 min.
OWNER_PRESSES = [
    (FACTORY, "message", "f1", _at(10, 13, 10)),
    *_pair(FACTORY, "message", "f158-milestones-don-t", 10, 19),
    *_pair(TRAVEL, "message", "f1-first-trip", 11, 13),
    *_pair(FACTORY, "message", "f172", 12, 8),
    *_pair(FACTORY, "plant", None, 13, 6),
    *_pair(FACTORY, "message", "f1", 14, 4),
    (FACTORY, "pause", None, _at(10, 20, 15)),
    (FACTORY, "resume", None, _at(10, 20, 15, 2)),
    (FACTORY, "message", "f200", _at(10, 20, 16)),
    (FACTORY, "message", "f201", _at(10, 20, 17)),
]
OWNER_ITEMS = [
    (FACTORY, _at(10, 14, 8), _at(10, 14, 10)),  # 2 h, the week of 12 Oct
    (FACTORY, _at(10, 20, 8), _at(10, 20, 9)),  # 1 h
    (FACTORY, _at(10, 20, 8), _at(10, 20, 11)),  # 3 h: the median of the week of 19 Oct
    (FACTORY, _at(10, 21, 8), _at(10, 21, 16)),  # 8 h
]
OWNER_TITLES = [
    (FACTORY, "f158-milestones-don-t", "Milestones don't matter"),
    (TRAVEL, "f1-first-trip", "First trip"),
    (FACTORY, "f172", "Reserve lever"),
    (FACTORY, "f1", "Factory line"),
]


@pytest.fixture
def owner_client(client, tmp_path):
    """``client``'s weeks, with the owner's presses, waits and card titles above."""
    _owner(tmp_path, presses=OWNER_PRESSES, items=OWNER_ITEMS, titles=OWNER_TITLES)
    return client


def _time_panel(html: str) -> str:
    found = re.search(r'<section class="panel report-time">(.*?)</section>', html, re.S)
    assert found
    return found[1]


def _time_rows(html: str) -> list[tuple[str, str, str, str]]:
    """Where your time went's rows: (project, key, title, minutes)."""
    rows = re.findall(r'<div class="time-row[^"]*">(.*?)</div>', _time_panel(html), re.S)
    found = []
    for row in rows:
        project = re.search(r'<span class="p">([^<]*)</span>', row)
        key = re.search(r"<b>([^<]*)</b>", row)
        title = re.search(r'<span class="t">([^<]*)</span>', row)
        minutes = re.search(r'<span class="m">([^<]*)</span>', row)
        assert title and minutes
        found.append(
            (
                project[1] if project else "",
                key[1] if key else "",
                unescape(title[1]),
                minutes[1],
            )
        )
    return found


def test_the_week_in_numbers_ends_with_your_time_and_waited_for_you(owner_client):
    tiles = _tiles(owner_client.get("/reports/2026-10-19").text)
    assert list(tiles)[-2:] == ["owner-hours", "owner-waited"]
    assert tiles["owner-hours"] == ("1.5 h", "0.1 h the week before")  # 92 min; 5 min
    assert tiles["owner-waited"] == ("3.0 h", "median of 3 items · 2.0 h the week before")


def test_a_week_with_nothing_resolved_says_nothing_waited(owner_client):
    tiles = _tiles(owner_client.get("/reports/2026-10-26").text)
    assert tiles["owner-hours"] == ("0.0 h", "1.5 h the week before")
    assert tiles["owner-waited"] == ("nothing waited", "3.0 h the week before")
    first = _tiles(owner_client.get("/reports/2026-10-12").text)  # the first recorded week
    assert first["owner-hours"] == ("0.1 h", "not recorded the week before")
    assert first["owner-waited"] == ("2.0 h", "median of 1 item · not recorded the week before")


def test_a_week_before_the_first_press_says_not_recorded(owner_client):
    html = owner_client.get("/reports/2026-10-05").text
    tiles = _tiles(html)
    assert tiles["owner-hours"][0] == "not recorded"
    assert tiles["owner-waited"][0] == "not recorded"
    assert "Not recorded" in _time_panel(html)
    assert _time_rows(html) == []


def test_where_your_time_went_is_the_top_6_cards_then_everything_else(owner_client):
    assert _time_rows(owner_client.get("/reports/2026-10-19").text) == [
        ("", "F158", "Milestones don't matter", "24 min"),
        (TRAVEL, "F1", "First trip", "18 min"),  # another project than the factory's own
        ("", "F172", "Reserve lever", "13 min"),
        ("", "", PLANTING, "11 min"),
        ("", "F1", "Factory line", "9 min"),
        ("", "", STEERING, "7 min"),
        ("", "", "Everything else · 2 more", "10 min"),  # f200 and f201
    ]


def test_an_hour_or_more_reads_in_hours_and_minutes_and_bars_follow_the_minutes():
    owner = OwnerTime(
        by_card=[CardTime(None, None, PLANTING, 95.0), CardTime("f1", TRAVEL, "First trip", 38.0)]
    )
    rows = time_rows(owner, FACTORY)
    assert [(r.key, r.project, r.minutes, r.width) for r in rows] == [
        (None, None, "1 h 35", 100.0),
        ("F1", TRAVEL, "38 min", 40.0),
    ]
    # one project's own page prefixes no card
    assert [r.project for r in time_rows(owner, None)] == [None, None]


def test_the_panel_says_where_its_numbers_come_from(owner_client):
    note = "Counted from your presses on the dashboard; terminal sessions are not included."
    assert note in _time_panel(owner_client.get("/reports/2026-10-19").text)
    assert note in _time_panel(owner_client.get("/reports/2026-10-05").text)


def test_the_panel_counts_sittings_days_and_actions_by_kind(owner_client):
    counts = re.search(
        r'<div class="time-counts">(.*?)</div>',
        _time_panel(owner_client.get("/reports/2026-10-19").text),
        re.S,
    )
    assert counts
    found = re.findall(r"<span[^>]*><b>(\d+)</b> ([^<]*)</span>", counts[1])
    assert found == [
        ("8", "sittings"),
        ("1", "day"),
        ("10", "message"),
        ("2", "plant"),
        ("1", "pause"),
        ("1", "resume"),
    ]


def test_each_weeks_hours_bar_has_the_owners_part_from_the_first_recorded_week(owner_client):
    html = owner_client.get("/reports/2026-10-19").text
    hours = _charts(html)["report-hours"]
    at = hours["labels"].index("19 Oct")
    assert hours["owner"][: at + 2] == [None, None, 0.1, 1.5, 0.0]  # 28 Sep, 5 Oct unrecorded
    key = re.search(r'data-chart="report-hours".*?<div class="key">(.*?)</div>', html, re.S)
    assert key
    assert '<span class="unrecorded">You: not recorded before 12 Oct</span>' in key[1]


def test_with_no_press_ever_every_week_is_not_recorded(client):
    html = client.get("/reports/2026-10-19").text
    assert set(_charts(html)["report-hours"]["owner"]) == {None}
    assert '<span class="unrecorded">You: not recorded</span>' in html
    assert _tiles(html)["owner-hours"][0] == "not recorded"


def test_one_project_shows_its_own_time_and_cards_only(owner_client):
    html = owner_client.get(f"/reports/2026-10-19?scope={TRAVEL}").text
    tiles = _tiles(html)
    assert tiles["owner-hours"] == ("0.3 h", "0.0 h the week before")  # its F1's 18 min
    assert tiles["owner-waited"] == ("nothing waited", "nothing waited the week before")
    assert _time_rows(html) == [("", "F1", "First trip", "18 min")]  # no prefix on its own page
    hours = _charts(html)["report-hours"]
    assert hours["owner"][hours["labels"].index("19 Oct")] == 0.3


def test_on_a_phone_the_owners_parts_add_no_sideways_scroll(page, owner_client):
    page.set_viewport_size(PHONE)
    open_page(page, owner_client, "/reports/2026-10-19")
    page.wait_for_function(
        "() => document.querySelectorAll('[data-chart][data-drawn]').length === 8"
    )
    page.evaluate("() => document.fonts.ready")
    assert layout_problems(page) == []
    scrollers = page.evaluate(
        """() => [...document.querySelectorAll('main *')]
          .filter((el) => ['auto', 'scroll'].includes(getComputedStyle(el).overflowX)
            && el.scrollWidth > el.clientWidth + 1)
          .map((el) => el.className)"""
    )
    assert set(scrollers) <= {"scroll"}
    # the drawn graph says which weeks weren't recorded, and draws the owner's part in ink
    drawn = page.locator('[data-chart="report-hours"] svg')
    assert drawn.locator("text", has_text="not recorded").count() == 2  # 28 Sep, 5 Oct
    ink = page.evaluate(
        "() => getComputedStyle(document.documentElement).getPropertyValue('--fg').trim()"
    )
    fills = page.evaluate(
        """() => [...document.querySelectorAll('[data-chart="report-hours"] svg path')]
          .map((p) => p.getAttribute('fill'))"""
    )
    assert _rgb(ink) in {_rgb(f) for f in fills if f and f.startswith(("#", "rgb"))}


# --- one pass over the database (f59-06, F59 D10) ----------------------------------------


def _four_weeks(tmp_path):
    """``db``'s four weeks (28 Sep to 19 Oct) with the last attempts of ``_last_attempts``
    moved into them, and the owner's presses, waits and card titles of the page's tests."""
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        factory = metrics.upsert_project(conn, FACTORY)
        run = metrics.upsert_run(conn, factory, "20261005-090000")

        def ticket(key):
            return metrics.upsert_ticket(conn, factory, key, milestone_id=None, kind="developer")

        s01, s02, q01, q02 = (ticket(k) for k in ("s-01", "s-02", "q-01", "q-02"))
        _job(conn, run, s01, "last-attempt", SONNET, _at(10, 6, 10), 20, cost=0.5)
        _job(conn, run, s02, "last-attempt", SONNET, _at(10, 7, 10), 20, "failed", cost=0.75)
        _job(conn, run, s02, "escalation", OPUS, _at(10, 13, 11), 30, cost=2.0)
        _job(conn, run, q01, "direction", COPILOT, _at(10, 11, 23), 5)
        _job(conn, run, q01, "last-attempt", REAL_QWEN, _at(10, 12, 0, 30), 30)
        _job(conn, run, q02, "direction", COPILOT, _at(10, 20, 8), 5)
        _job(conn, run, q02, "developer", REAL_QWEN, _at(10, 20, 9), 30, "failed")
        _job(conn, run, q02, "last-attempt", REAL_QWEN, _at(10, 21, 10), 30, "failed")
    finally:
        conn.close()
    _owner(tmp_path, presses=OWNER_PRESSES, items=OWNER_ITEMS, titles=OWNER_TITLES)
    return queries.connect(path)


@pytest.mark.parametrize("projects", [BOTH, [FACTORY], [TRAVEL], []])
def test_series_gives_the_same_weeks_as_week_does_one_by_one(db, tmp_path, projects):
    conn = _four_weeks(tmp_path)
    found = series(conn, projects)
    assert found == [week(conn, projects, monday) for monday in reversed(weeks(conn, projects))]
    if projects == BOTH:  # the fixture reaches every number it compares
        assert any(w.last_attempts for w in found)
        assert any(w.owner and w.owner.by_card for w in found)
        assert any(w.owner and w.owner.waited_items for w in found)
        assert any(w.savings for w in found) and any(w.milestones_done for w in found)
        assert any(w.previous and w.previous.last_attempts for w in found)


LIVE_WEEKS = 13  # the live metrics database on 22 Dec 2026 (f59-06)
LIVE_PROJECTS = 13
LIVE_MILESTONES = 247  # ended
LIVE_JOBS = 3808
LIVE_PRESSES = 2460


@pytest.fixture(scope="module")
def live_size(tmp_path_factory):
    """A metrics database of the live one's size, over the 13 weeks up to this one: 13
    projects, 247 ended milestones of 3 tickets each, 3,808 jobs of every role, 2,460 presses
    and some waits on the desk."""
    path = tmp_path_factory.mktemp("live") / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    first = monday_of(datetime.now().astimezone()) - timedelta(weeks=LIVE_WEEKS - 1)
    start = datetime(first.year, first.month, first.day, 9).astimezone()
    span = timedelta(weeks=LIVE_WEEKS - 1, days=2)  # up to this week's Wednesday at most
    roles = [
        ("direction", COPILOT),
        ("developer", REAL_QWEN),
        ("last-attempt", REAL_QWEN),
        ("escalation", OPUS),
        ("last-attempt", SONNET),
        ("lead-ticket", OPUS),
        ("review", OPUS),
        ("checkpoint", OPUS),
    ]
    try:
        conn.execute("BEGIN")
        names = [FACTORY] + [f"project-{n:02d}" for n in range(1, LIVE_PROJECTS)]
        ids = [metrics.upsert_project(conn, name) for name in names]
        runs = [metrics.upsert_run(conn, i, "20261001-090000") for i in ids]
        tickets: list[tuple[int, int, int]] = []  # (project index, ticket id, milestone id)
        for m in range(LIVE_MILESTONES):
            p = m % LIVE_PROJECTS
            ended = start + span * (m + 1) / (LIVE_MILESTONES + 1)
            milestone = metrics.upsert_milestone(
                conn, ids[p], f"f{m}-card-{m}", title=f"Card {m}", ended=ended.isoformat()
            )
            for t in range(3):
                lead = t == 2
                tickets.append(
                    (
                        p,
                        metrics.upsert_ticket(
                            conn,
                            ids[p],
                            f"f{m}-0{t}",
                            milestone_id=milestone,
                            kind="lead" if lead else "developer",
                            merged_by=OPUS if lead else REAL_QWEN,
                            commit="a" * 40,
                            lines_changed=40 + t,
                            difficulty=1 + m % 5 if lead else None,
                        ),
                        milestone,
                    )
                )
        for n in range(LIVE_JOBS):
            p, ticket_id, milestone = tickets[n % len(tickets)]
            role, agent = roles[n % len(roles)]
            at = start + span * n / LIVE_JOBS
            job = metrics.start_job(
                conn,
                runs[p],
                ticket_id=None if role == "review" else ticket_id,
                milestone_id=milestone,
                role=role,
                agent=agent,
                attempt=n,
                started=at.isoformat(),
            )
            outcome = ("passed", "failed", "timeout")[n % 3]
            finished = (at + timedelta(minutes=20 + n % 40)).isoformat()
            cost = 0.4 + n % 7 / 10 if queries.is_claude(agent) else None
            metrics.finish_job(conn, job, ended=finished, outcome=outcome, cost_usd=cost)
        for n in range(LIVE_PRESSES):
            at = start + span * n / LIVE_PRESSES
            subject = f"f{n % LIVE_MILESTONES}" if n % 4 else None
            kind = ("plant", "message", "approve", "pause")[n % 4]
            metrics.add_request(conn, ids[n % LIVE_PROJECTS], kind, subject, None, at.isoformat())
        for n in range(300):
            at = start + span * n / 300
            item = metrics.upsert_owner_item(
                conn, ids[n % LIVE_PROJECTS], "verdict", f"item-{n}", created=at.isoformat()
            )
            metrics.resolve_owner_item(conn, item, (at + timedelta(hours=n % 9)).isoformat())
        conn.execute("COMMIT")
    finally:
        conn.close()
    return path


def _live_client(path, statements: list[str] | None = None) -> TestClient:
    """The dashboard over ``path``; each SQL statement it runs is added to ``statements``."""
    from factory_dashboard.app import create_app, get_db

    app = create_app(path, FACTORY)
    if statements is not None:

        def traced():
            conn = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
            conn.row_factory = sqlite3.Row
            conn.set_trace_callback(statements.append)
            try:
                yield conn
            finally:
                conn.close()

        app.dependency_overrides[get_db] = traced
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_reports_on_the_live_size_opens_timed(live_size):
    """Timed with ``--durations`` (f59-06): the time is written in the card's As built."""
    response = _live_client(live_size).get("/reports")
    assert response.status_code == 200
    assert f"<h1>Week of {_label(monday_of(datetime.now().astimezone()) - timedelta(7))}" in (
        response.text
    )


def test_reports_on_the_live_size_reads_the_jobs_table_at_most_twice(live_size, monkeypatch):
    """Every week's numbers, the strip and who did what come from the page's own reads; the
    frame every page shares (the top bar, the running lane) is left out, as ``render``'s."""
    from fastapi.responses import HTMLResponse

    from factory_dashboard import reports

    drawn: list[dict[str, Any]] = []

    def frame(request, conn, project, template, context, **_):
        drawn.append(context)
        return HTMLResponse("")

    monkeypatch.setattr(reports, "render", frame)
    statements: list[str] = []
    assert _live_client(live_size, statements).get("/reports").status_code == 200
    assert len(drawn[0]["charts"]["report-hours"]["labels"]) == LIVE_WEEKS
    reads = [s for s in statements if re.search(r"\b(FROM|JOIN)\s+jobs\b", s, re.I)]
    assert len(reads) <= 2, f"{len(reads)} reads of jobs, of {len(statements)} statements"


def _rgb(colour: str) -> str:
    """``#dfe4e8`` or ``rgb(223,228,232)`` as ``223,228,232``."""
    colour = colour.strip().lower()
    if colour.startswith("#"):
        return ",".join(str(int(colour[i : i + 2], 16)) for i in (1, 3, 5))
    return ",".join(
        p.strip() for p in colour[colour.index("(") + 1 : colour.index(")")].split(",")[:3]
    )


# --- by_project (f59-09) ------------------------------------------------------------------


def test_by_project_two_projects_counts_merged_dollars_hours_and_share(tmp_path):
    """On a fixture of two projects, each project's merged, dollars, hours, share and
    signed-off list match its jobs and milestones; the project with more merged comes first."""
    # First set up the fixture: softfield has 3 merged, travel-companion has 1 merged.
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        factory = metrics.upsert_project(conn, FACTORY)
        travel = metrics.upsert_project(conn, TRAVEL)

        m1 = metrics.upsert_milestone(
            conn,
            factory,
            "m1",
            title="Milestone m1",
            state="done",
            ended=_at(10, 19, 12).isoformat(),
        )
        t1 = metrics.upsert_milestone(
            conn,
            travel,
            "t1",
            title="Milestone t1",
            state="done",
            ended=_at(10, 19, 14).isoformat(),
        )

        run = metrics.upsert_run(conn, factory, "20261019-090000")
        trip = metrics.upsert_run(conn, travel, "20261019-090000")

        def ticket(project, key, milestone=None, kind="developer", merged_by=None, lines=None):
            return metrics.upsert_ticket(
                conn,
                project,
                key,
                milestone_id=milestone,
                kind=kind,
                merged_by=merged_by,
                commit="a" * 40 if merged_by else None,
                lines_changed=lines,
            )

        # softfield: 3 merged, $4.00, 3.0 h
        f101 = ticket(factory, "f1-01", m1, kind="lead", merged_by=OPUS, lines=100)
        _job(conn, run, f101, "lead-ticket", OPUS, _at(10, 19, 9), 60, cost=3.0)
        f102 = ticket(factory, "f1-02", m1, kind="lead", merged_by=OPUS, lines=20)
        _job(conn, run, f102, "lead-ticket", OPUS, _at(10, 19, 10), 60, cost=1.0)
        f103 = ticket(factory, "f1-03", m1, kind="lead", merged_by=OPUS, lines=5)
        _job(conn, run, f103, "lead-ticket", OPUS, _at(10, 19, 11), 60, cost=0.0)

        # travel-companion: 1 merged, $1.00, 1.0 h
        t01 = ticket(travel, "t-01", t1, kind="lead", merged_by=OPUS, lines=50)
        _job(conn, trip, t01, "lead-ticket", OPUS, _at(10, 19, 9), 60, cost=1.0)

        found = by_project(conn, [FACTORY, TRAVEL], date(2026, 10, 19))
    finally:
        conn.close()

    assert len(found) == 2

    # softfield first (more merged: 3 vs 1)
    assert found[0].name == FACTORY
    assert found[0].merged == 3
    assert found[0].dollars == pytest.approx(4.0)
    assert found[0].hours == pytest.approx(3.0)
    assert found[0].share == 75  # 3/4 * 100
    assert found[0].signed_off == [("M1", "Milestone m1", "m1", FACTORY)]

    assert found[1].name == TRAVEL
    assert found[1].merged == 1
    assert found[1].dollars == pytest.approx(1.0)
    assert found[1].hours == pytest.approx(1.0)
    assert found[1].share == 25  # 1/4 * 100
    assert found[1].signed_off == [("T1", "Milestone t1", "t1", TRAVEL)]


def test_milestone_not_done_is_not_in_signed_off(tmp_path):
    """A milestone ended that week but not done is not in signed_off; one ended the week
    before is not either."""
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        factory = metrics.upsert_project(conn, FACTORY)

        # Done milestone ended this week
        m_done = metrics.upsert_milestone(
            conn, factory, "m1", title="Done m1", state="done", ended=_at(10, 19, 12).isoformat()
        )
        # Building milestone ended this week (should NOT appear)
        metrics.upsert_milestone(
            conn,
            factory,
            "m2",
            title="Building m2",
            state="building",
            ended=_at(10, 19, 14).isoformat(),
        )
        # Done milestone ended the week before (should NOT appear)
        metrics.upsert_milestone(
            conn, factory, "m3", title="Old m3", state="done", ended=_at(10, 14, 12).isoformat()
        )

        run = metrics.upsert_run(conn, factory, "20261019-090000")
        f1 = metrics.upsert_ticket(
            conn,
            factory,
            "f1-01",
            milestone_id=m_done,
            kind="lead",
            merged_by=OPUS,
            commit="a" * 40,
            lines_changed=10,
        )
        _job(conn, run, f1, "lead-ticket", OPUS, _at(10, 19, 9), 30, cost=1.0)

        found = by_project(conn, [FACTORY], date(2026, 10, 19))
    finally:
        conn.close()

    assert len(found) == 1
    assert found[0].signed_off == [("M1", "Done m1", "m1", FACTORY)]
    assert ("M2", "Building m2", "m2", FACTORY) not in found[0].signed_off
    assert ("M3", "Old m3", "m3", FACTORY) not in found[0].signed_off


def test_project_with_no_work_is_not_in_list(tmp_path):
    """A project with no work that week is not in the list."""
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        factory = metrics.upsert_project(conn, FACTORY)

        # Only softfield has work
        m1 = metrics.upsert_milestone(
            conn, factory, "m1", title="M1", state="done", ended=_at(10, 19, 12).isoformat()
        )
        run = metrics.upsert_run(conn, factory, "20261019-090000")
        f1 = metrics.upsert_ticket(
            conn,
            factory,
            "f1-01",
            milestone_id=m1,
            kind="lead",
            merged_by=OPUS,
            commit="a" * 40,
            lines_changed=10,
        )
        _job(conn, run, f1, "lead-ticket", OPUS, _at(10, 19, 9), 30, cost=1.0)

        found = by_project(conn, [FACTORY, TRAVEL], date(2026, 10, 19))
    finally:
        conn.close()

    assert len(found) == 1
    assert found[0].name == FACTORY


def test_by_project_empty_projects_returns_empty_list(db):
    """An empty project list returns an empty list."""
    found = by_project(db, [], date(2026, 10, 19))
    assert found == []


def test_by_project_sorts_by_merged_then_name(db, tmp_path):
    """Most merged first, then by name."""
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        zeta = metrics.upsert_project(conn, "zeta-project")
        alpha = metrics.upsert_project(conn, "alpha-project")

        m_zeta = metrics.upsert_milestone(
            conn, zeta, "m1", title="M1", state="done", ended=_at(10, 19, 12).isoformat()
        )
        m_alpha = metrics.upsert_milestone(
            conn, alpha, "m1", title="M1", state="done", ended=_at(10, 19, 12).isoformat()
        )

        run_z = metrics.upsert_run(conn, zeta, "20261019-090000")
        run_a = metrics.upsert_run(conn, alpha, "20261019-090000")

        def ticket(project, key, milestone=None, kind="developer", merged_by=None, lines=None):
            return metrics.upsert_ticket(
                conn,
                project,
                key,
                milestone_id=milestone,
                kind=kind,
                merged_by=merged_by,
                commit="a" * 40 if merged_by else None,
                lines_changed=lines,
            )

        # zeta: 1 merged
        z1 = ticket(zeta, "z-01", m_zeta, kind="lead", merged_by=OPUS, lines=10)
        _job(conn, run_z, z1, "lead-ticket", OPUS, _at(10, 19, 9), 30, cost=1.0)

        # alpha: 1 merged (tie on merged, alpha should come first by name)
        a1 = ticket(alpha, "a-01", m_alpha, kind="lead", merged_by=OPUS, lines=10)
        _job(conn, run_a, a1, "lead-ticket", OPUS, _at(10, 19, 9), 30, cost=1.0)

        found = by_project(conn, ["zeta-project", "alpha-project"], date(2026, 10, 19))
    finally:
        conn.close()

    assert len(found) == 2
    # Tie on merged (1 each), so sorted by name
    assert found[0].name == "alpha-project"
    assert found[1].name == "zeta-project"


def _utc_at_monday_oct19() -> datetime:
    """Monday 19 Oct 00:10 local (Paris) = Sunday 22:10 UTC."""
    return _at(10, 19, 0, 10).astimezone(UTC)


def _utc_at_monday_oct26() -> datetime:
    """Monday 26 Oct 00:10 local (Paris) = Sunday 22:10 UTC."""
    return _at(10, 26, 0, 10).astimezone(UTC)


def test_by_project_local_monday_edges(paris, tmp_path):
    """In Paris, with times stored in UTC: a job started Monday 19 Oct 00:10 local is in
    by_project's week of 19 Oct and not in the week of 12 Oct; one started Monday 26 Oct
    00:10 local is not in the week of 19 Oct. The same two edges hold for a done milestone's
    ended and signed_off. On that data, each project's merged equals the sum of week(conn,
    [project], monday).merged for the same Monday. _by_project, given a book, runs no SQL
    statement."""
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        factory = metrics.upsert_project(conn, FACTORY)
        travel = metrics.upsert_project(conn, TRAVEL)

        # --- week of 19 Oct edges ---

        # Milestone done Monday 19 Oct 00:10 local = Sunday 22:10 UTC
        m19 = metrics.upsert_milestone(
            conn,
            factory,
            "m19",
            title="Milestone m19",
            state="done",
            ended=_utc_at_monday_oct19().isoformat(),
        )

        # Milestone done Monday 26 Oct 00:10 local = Sunday 22:10 UTC
        m26 = metrics.upsert_milestone(
            conn,
            travel,
            "m26",
            title="Milestone m26",
            state="done",
            ended=_utc_at_monday_oct26().isoformat(),
        )

        run_f = metrics.upsert_run(conn, factory, "20261019-090000")
        run_t = metrics.upsert_run(conn, travel, "20261026-090000")

        def ticket(project, key, milestone=None, kind="developer", merged_by=None, lines=None):
            return metrics.upsert_ticket(
                conn,
                project,
                key,
                milestone_id=milestone,
                kind=kind,
                merged_by=merged_by,
                commit="a" * 40 if merged_by else None,
                lines_changed=lines,
            )

        # Job started Monday 19 Oct 00:10 local = Sunday 22:10 UTC
        f1 = ticket(factory, "f-01", m19, kind="lead", merged_by=OPUS, lines=10)
        _job(conn, run_f, f1, "lead-ticket", OPUS, _utc_at_monday_oct19(), 30, cost=1.0)

        # Job started Monday 26 Oct 00:10 local = Sunday 22:10 UTC
        t1 = ticket(travel, "t-01", m26, kind="lead", merged_by=OPUS, lines=10)
        _job(conn, run_t, t1, "lead-ticket", OPUS, _utc_at_monday_oct26(), 30, cost=1.0)

        # --- Verify week of 19 Oct ---
        found_19 = by_project(conn, [FACTORY, TRAVEL], date(2026, 10, 19))
        factory_19 = next((p for p in found_19 if p.name == FACTORY), None)
        travel_19 = next((p for p in found_19 if p.name == TRAVEL), None)

        assert factory_19 is not None, "factory should appear in week of 19 Oct"
        assert factory_19.merged == 1
        assert ("M19", "Milestone m19", "m19", FACTORY) in factory_19.signed_off

        assert travel_19 is None, "travel should not appear in week of 19 Oct"

        # Neither Monday 19 Oct's job nor its milestone is in the week before
        assert by_project(conn, [FACTORY, TRAVEL], date(2026, 10, 12)) == []

        # --- Verify week of 26 Oct ---
        found_26 = by_project(conn, [FACTORY, TRAVEL], date(2026, 10, 26))
        factory_26 = next((p for p in found_26 if p.name == FACTORY), None)
        travel_26 = next((p for p in found_26 if p.name == TRAVEL), None)

        assert factory_26 is None, "factory should not appear in week of 26 Oct"
        assert travel_26 is not None, "travel should appear in week of 26 Oct"
        assert travel_26.merged == 1
        assert ("M26", "Milestone m26", "m26", TRAVEL) in travel_26.signed_off

        # --- merged equals sum of week() per project ---
        for monday in [date(2026, 10, 19), date(2026, 10, 26)]:
            for project in [FACTORY, TRAVEL]:
                merged = sum(p.merged for p in by_project(conn, [project], monday))
                counted = sum(week(conn, [project], monday).merged.values())
                assert merged == counted, f"merged mismatch for {project} week {monday}"

        # --- _by_project runs no SQL ---
        book = _book(conn, [FACTORY, TRAVEL], _every_job(conn))
        statements: list[str] = []
        conn.set_trace_callback(statements.append)
        _by_project(book, [FACTORY, TRAVEL], date(2026, 10, 19))
        conn.set_trace_callback(None)
        assert statements == [], f"_by_project ran SQL: {statements}"
    finally:
        conn.close()


# --- each project's panel (f59-10, F59 D13) ----------------------------------------------


@pytest.fixture
def signed_client(client, tmp_path):
    """``client``'s weeks with, in the week of 19 Oct, five milestones signed off in softfield
    and travel-companion's t1."""
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    try:
        factory = metrics.upsert_project(conn, FACTORY)
        travel = metrics.upsert_project(conn, TRAVEL)
        for n in range(1, 6):
            metrics.upsert_milestone(
                conn,
                factory,
                f"f{n}-card",
                title=f"Factory <card> {n} of the `line`",
                state="done",
                ended=_at(10, 20, n).isoformat(),
            )
        metrics.upsert_milestone(conn, travel, "t1", title="First trip", state="done")
    finally:
        conn.close()
    return client


def _projects_panel(html: str) -> str:
    found = re.findall(r'<section class="panel report-projects">(.*?)</section>', html, re.S)
    assert len(found) == 1
    return str(found[0])


def _words(html: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def _plates(html: str) -> list[dict[str, Any]]:
    """Each project's plate: name, share, bar width, facts, whether its list is open (None:
    no list), the list's summary and its (key, title) rows."""
    found = []
    for plate in re.split(r'<div class="share-plate">', _projects_panel(html))[1:]:
        name = re.search(r'<b class="name">([^<]*)</b>', plate)
        share = re.search(r'<span class="share">([^<]*)</span>', plate)
        width = re.search(r'<i style="width: (\d+)%">', plate)
        facts = re.search(r'<p class="facts">(.*?)</p>', plate, re.S)
        assert name and share and width and facts
        folded = re.search(r"<details( open)?>\s*<summary>(.*?)</summary>", plate, re.S)
        found.append(
            {
                "name": name[1],
                "share": share[1],
                "width": int(width[1]),
                "facts": _words(facts[1]),
                "open": bool(folded[1]) if folded else None,
                "summary": _words(folded[2]) if folded else None,
                "rows": _signed_rows(plate),
                "said": _words(plate),
            }
        )
    return found


def _signed_rows(html: str) -> list[tuple[str, str]]:
    found = re.findall(
        r'<li><a[^>]*href="([^"]*)"[^>]*><span class="k">([^<]*)</span>(.*?)</a></li>', html, re.S
    )
    return [(key, _words(title)) for href, key, title in found]


def test_each_project_has_its_share_facts_and_signed_off_list_most_merged_first(signed_client):
    html = signed_client.get("/reports/2026-10-19").text
    assert "Each project this week" in _projects_panel(html)
    travel, factory = _plates(html)
    assert (travel["name"], travel["share"], travel["width"]) == (TRAVEL, "67%", 67)
    assert travel["facts"] == (
        "2 tickets merged · 1 milestone signed off · $1.00 of Claude · 1.5 h of agents' work"
    )
    assert (travel["summary"], travel["open"]) == ("Signed off · 1", True)
    assert travel["rows"] == [("T1", "First trip")]
    assert (factory["name"], factory["share"], factory["width"]) == (FACTORY, "33%", 33)
    assert factory["facts"] == (
        "1 ticket merged · 5 milestones signed off · $2.00 of Claude · 0.7 h of agents' work"
    )
    assert (factory["summary"], factory["open"]) == ("Signed off · 5", False)  # more than four
    assert factory["rows"][0] == ("F1", "Factory <card> 1 of the line")
    assert [key for key, _ in factory["rows"]] == ["F1", "F2", "F3", "F4", "F5"]
    assert "Factory &lt;card&gt; 1 of the <code>line</code>" in html


def test_the_projects_panel_comes_right_after_the_week_in_numbers(client):
    html = client.get("/reports/2026-10-19").text
    panels = re.findall(r'<section class="panel (report-[a-z]+)">', html)
    assert panels[panels.index("report-numbers") + 1] == "report-projects"
    assert panels[panels.index("report-projects") + 1] == "report-read"


def test_a_projects_page_shows_only_its_own_signed_off_list_open(signed_client):
    html = signed_client.get(f"/reports/2026-10-19?scope={FACTORY}").text
    panel = _projects_panel(html)
    assert "Signed off this week" in panel
    assert "Each project this week" not in panel
    assert "share-plate" not in panel and "<details" not in panel  # open: nothing folds it
    assert [key for key, _ in _signed_rows(panel)] == ["F1", "F2", "F3", "F4", "F5"]
    assert "First trip" not in panel


def test_a_week_with_nothing_signed_off_says_so(client):
    plates = _plates(client.get("/reports/2026-10-12").text)  # m1 ended, but isn't done
    assert [p["name"] for p in plates] == [FACTORY]
    assert plates[0]["open"] is None
    assert "Nothing signed off this week" in plates[0]["said"]
    scoped = client.get(f"/reports/2026-10-12?scope={FACTORY}").text
    assert "Nothing signed off this week" in _projects_panel(scoped)
    idle = client.get("/reports/2026-10-05").text  # no project worked
    assert "Nothing signed off this week" in _projects_panel(idle)
    assert _plates(idle) == []


def test_on_a_phone_the_project_plates_fit_and_their_bars_are_ink(page, signed_client, tmp_path):
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    try:
        travel = metrics.upsert_project(conn, TRAVEL)
        metrics.upsert_milestone(conn, travel, "t1", title="A" * 90)  # one long word
    finally:
        conn.close()
    page.set_viewport_size(PHONE)
    open_page(page, signed_client, "/reports/2026-10-19")
    page.evaluate("() => document.fonts.ready")
    assert layout_problems(page) == []
    drawn = page.evaluate(
        """() => {
          const probe = document.body.appendChild(document.createElement('i'));
          probe.style.color = 'var(--ink-2)';
          const ink = getComputedStyle(probe).color;
          return {ink, plates: [...document.querySelectorAll('.share-plate')].map((p) => ({
            notch: getComputedStyle(p).clipPath,
            stripe: getComputedStyle(p, '::before').backgroundImage,
            fill: getComputedStyle(p.querySelector('.share-bar i')).backgroundColor,
            part: p.querySelector('.share-bar i').getBoundingClientRect().width
              / p.querySelector('.share-bar').getBoundingClientRect().width,
            fits: p.scrollWidth <= p.clientWidth + 1,
          }))};
        }"""
    )
    assert len(drawn["plates"]) == 2
    for plate, share in zip(drawn["plates"], (0.67, 0.33), strict=True):
        assert plate["notch"].startswith("polygon")
        assert plate["stripe"].startswith("repeating-linear-gradient")
        assert plate["fill"] == drawn["ink"]
        assert plate["part"] == pytest.approx(share, abs=0.01)
        assert plate["fits"]


# --- opening a report clears it (f59-14, F59 D14) -----------------------------------------


def _report_item(tmp_path, monday: str) -> None:
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    try:
        factory = metrics.upsert_project(conn, FACTORY)
        metrics.upsert_owner_item(conn, factory, "report", monday, text="A report.")
    finally:
        conn.close()


def _read_posts(html: str) -> list[dict[str, str]]:
    """What the page posts to the runner as it loads."""
    tags = re.findall(r'<[^>]*hx-trigger="load"[^>]*>', html)
    return [
        json.loads(unescape(re.findall(r"hx-vals='([^']*)'", tag)[0]))
        for tag in tags
        if 'hx-post="/requests"' in tag
    ]


@pytest.mark.parametrize(
    "url",
    [
        "/reports/2026-10-19",
        f"/reports/2026-10-19?scope={TRAVEL}",
        f"/reports/2026-10-19?project={TRAVEL}",
    ],
)
def test_a_week_with_an_open_report_item_posts_one_read_report(client, tmp_path, url):
    _report_item(tmp_path, "2026-10-19")
    assert _read_posts(client.get(url).text) == [
        {"kind": "read_report", "project": FACTORY, "subject": "2026-10-19"}
    ]


def test_opening_it_again_or_another_week_posts_none(client, tmp_path):
    _report_item(tmp_path, "2026-10-19")
    assert _read_posts(client.get("/reports/2026-10-12").text) == []
    [vals] = _read_posts(client.get("/reports/2026-10-19").text)
    headers = {"HX-Request": "true", "Origin": "http://127.0.0.1:8765"}
    assert client.post("/requests", data=vals, headers=headers).status_code == 200
    assert _read_posts(client.get("/reports/2026-10-19").text) == []


def test_a_week_with_no_open_item_posts_nothing(client):
    assert _read_posts(client.get("/reports/2026-10-19").text) == []


def test_signed_off_lines_link_to_their_card_page_in_own_project(signed_client):
    """Each signed-off milestone links to its card's page in its own project (F59 D18)."""
    html = signed_client.get("/reports/2026-10-19").text
    links = re.findall(r'<a[^>]*href="(/milestones/[^"]+)"[^>]*>', html)
    assert len(links) >= 6  # 5 from factory + 1 from travel
    factory_links = [href for href in links if "project=softfield" in href]
    travel_links = [href for href in links if "project=travel-companion" in href]
    assert len(factory_links) == 5
    assert len(travel_links) == 1
    assert "/milestones/f1-card?project=softfield" in factory_links
    assert "/milestones/f2-card?project=softfield" in factory_links
    assert "/milestones/f3-card?project=softfield" in factory_links
    assert "/milestones/f4-card?project=softfield" in factory_links
    assert "/milestones/f5-card?project=softfield" in factory_links
    assert "/milestones/t1?project=travel-companion" in travel_links


def test_signed_off_links_on_a_projects_page_use_that_projects_milestones(client, tmp_path):
    """On a project's own page, signed-off links point to that project's milestones."""
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    try:
        travel = metrics.upsert_project(conn, TRAVEL)
        metrics.upsert_milestone(
            conn, travel, "t1", title="Trip", state="done", ended=_at(10, 21, 12).isoformat()
        )
    finally:
        conn.close()
    html = client.get(f"/reports/2026-10-19?scope={TRAVEL}").text
    links = re.findall(r'<a[^>]*href="(/milestones/[^"]+)"[^>]*>', html)
    assert any("/milestones/t1?project=travel-companion" in href for href in links)


def test_two_projects_same_short_key_each_link_to_own_card(client, tmp_path):
    """Two projects with the same short key signed off in one week each link to their own card."""
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    try:
        factory = metrics.upsert_project(conn, FACTORY)
        other = metrics.upsert_project(conn, "other-project")
        # Both have a milestone with short key "M1"
        metrics.upsert_milestone(
            conn,
            factory,
            "m1-card",
            title="Factory M1",
            state="done",
            ended=_at(10, 20, 10).isoformat(),
        )
        metrics.upsert_milestone(
            conn,
            other,
            "m1-card",
            title="Other M1",
            state="done",
            ended=_at(10, 20, 11).isoformat(),
        )
        run = metrics.upsert_run(conn, factory, "20261019-090000")
        f1 = metrics.upsert_ticket(
            conn,
            factory,
            "f1-01",
            milestone_id=1,
            kind="lead",
            merged_by=OPUS,
            commit="a" * 40,
            lines_changed=10,
        )
        _job(conn, run, f1, "lead-ticket", OPUS, _at(10, 19, 9), 30, cost=1.0)
    finally:
        conn.close()
    html = client.get("/reports/2026-10-19").text
    links = re.findall(r'<a[^>]*href="(/milestones/[^"]+)"[^>]*>', html)
    factory_m1 = "/milestones/m1-card?project=softfield"
    other_m1 = "/milestones/m1-card?project=other-project"
    assert factory_m1 in links
    assert other_m1 in links


def test_archived_projects_appear_in_one_optgroup_after_active(client, tmp_path):
    """F59 D17: archived projects under one Archived group after active ones."""
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    try:
        factory = metrics.upsert_project(conn, FACTORY)
        travel = metrics.upsert_project(conn, TRAVEL)
        m1 = metrics.upsert_milestone(conn, factory, "m1", ended=_at(10, 15, 12).isoformat())
        t1 = metrics.upsert_milestone(conn, travel, "t1", ended=_at(10, 21, 12).isoformat())
        run = metrics.upsert_run(conn, factory, "20261019-090000")
        trip = metrics.upsert_run(conn, travel, "20261020-090000")
        f1 = metrics.upsert_ticket(
            conn, factory, "f1-01", milestone_id=m1, merged_by=QWEN, lines_changed=100
        )
        _job(conn, run, f1, "developer", QWEN, _at(10, 19, 9), 30)
        t2 = metrics.upsert_ticket(
            conn, travel, "t-02", milestone_id=t1, kind="lead", merged_by=OPUS, lines_changed=10
        )
        _job(conn, trip, t2, "lead-ticket", OPUS, _at(10, 20, 11), 30, cost=1.0)
        metrics.set_project_paused(conn, TRAVEL, metrics.ARCHIVED)
    finally:
        conn.close()
    html = client.get("/reports/2026-10-19").text
    sel = re.search(r"<select[^>]*data-reports-project-select[^>]*>(.*?)</select>", html, re.S)
    assert sel
    group = sel[1]
    # Options outside the Archived optgroup: "Whole factory" + active projects
    outside = group.split('<optgroup label="Archived">')[0]
    outside_opts = re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)</option>', outside)
    outside_values = [o[0] for o in outside_opts]
    outside_texts = [o[1] for o in outside_opts]
    assert outside_values == ["", FACTORY]
    assert outside_texts == ["Whole factory", FACTORY]
    # Options inside the Archived optgroup
    inside = group.split('<optgroup label="Archived">')[1].split("</optgroup>")[0]
    inside_opts = re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)</option>', inside)
    inside_values = [o[0] for o in inside_opts]
    inside_texts = [o[1] for o in inside_opts]
    assert inside_values == [TRAVEL]
    assert inside_texts == [f"{TRAVEL} · archived"]
    # The archived optgroup exists exactly once
    assert group.count('<optgroup label="Archived">') == 1
    assert group.count("</optgroup>") == 1


def test_two_archived_projects_share_one_optgroup(client, tmp_path):
    """F59 D17: two archived projects share the same Archived optgroup."""
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    try:
        factory = metrics.upsert_project(conn, FACTORY)
        travel = metrics.upsert_project(conn, TRAVEL)
        m1 = metrics.upsert_milestone(conn, factory, "m1", ended=_at(10, 15, 12).isoformat())
        t1 = metrics.upsert_milestone(conn, travel, "t1", ended=_at(10, 21, 12).isoformat())
        run = metrics.upsert_run(conn, factory, "20261019-090000")
        trip = metrics.upsert_run(conn, travel, "20261020-090000")
        f1 = metrics.upsert_ticket(
            conn, factory, "f1-01", milestone_id=m1, merged_by=QWEN, lines_changed=100
        )
        _job(conn, run, f1, "developer", QWEN, _at(10, 19, 9), 30)
        t2 = metrics.upsert_ticket(
            conn, travel, "t-02", milestone_id=t1, kind="lead", merged_by=OPUS, lines_changed=10
        )
        _job(conn, trip, t2, "lead-ticket", OPUS, _at(10, 20, 11), 30, cost=1.0)
        metrics.set_project_paused(conn, FACTORY, metrics.ARCHIVED)
        metrics.set_project_paused(conn, TRAVEL, metrics.ARCHIVED)
    finally:
        conn.close()
    html = client.get("/reports/2026-10-19").text
    sel = re.search(r"<select[^>]*data-reports-project-select[^>]*>(.*?)</select>", html, re.S)
    assert sel
    group = sel[1]
    # Options outside the Archived optgroup: only "Whole factory"
    outside = group.split('<optgroup label="Archived">')[0]
    outside_opts = re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)</option>', outside)
    outside_values = [o[0] for o in outside_opts]
    outside_texts = [o[1] for o in outside_opts]
    assert outside_values == [""]
    assert outside_texts == ["Whole factory"]
    # Options inside the Archived optgroup
    inside = group.split('<optgroup label="Archived">')[1].split("</optgroup>")[0]
    inside_opts = re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)</option>', inside)
    inside_values = [o[0] for o in inside_opts]
    inside_texts = [o[1] for o in inside_opts]
    assert inside_values == [FACTORY, TRAVEL]
    assert inside_texts == [f"{FACTORY} · archived", f"{TRAVEL} · archived"]
    assert group.count('<optgroup label="Archived">') == 1
    assert group.count("</optgroup>") == 1


def test_no_archived_group_when_none_archived(client):
    """No Archived optgroup when no project is archived."""
    html = client.get("/reports/2026-10-19").text
    sel = re.search(r"<select[^>]*data-reports-project-select[^>]*>(.*?)</select>", html, re.S)
    assert sel
    group = sel[1]
    assert '<optgroup label="Archived">' not in group
    assert "</optgroup>" not in group


def test_one_option_selected_when_project_is_archived(client, tmp_path):
    """Exactly one option is selected when the project shown is archived."""
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    try:
        travel = metrics.upsert_project(conn, TRAVEL)
        metrics.upsert_project(conn, FACTORY)
        t1 = metrics.upsert_milestone(conn, travel, "t1", ended=_at(10, 21, 12).isoformat())
        run = metrics.upsert_run(conn, travel, "20261019-090000")
        t2 = metrics.upsert_ticket(
            conn, travel, "t-02", milestone_id=t1, kind="lead", merged_by=OPUS, lines_changed=10
        )
        _job(conn, run, t2, "lead-ticket", OPUS, _at(10, 20, 11), 30, cost=1.0)
        metrics.set_project_paused(conn, TRAVEL, metrics.ARCHIVED)
    finally:
        conn.close()
    html = client.get("/reports/2026-10-19?scope=" + TRAVEL).text
    sel = re.search(r"<select[^>]*data-reports-project-select[^>]*>(.*?)</select>", html, re.S)
    assert sel
    group = sel[1]
    assert "scope=" + TRAVEL in html
    selected = re.findall(r'<option[^>]*value="([^"]*)"[^>]*selected[^>]*>', group)
    assert len(selected) == 1
    assert selected[0] == TRAVEL


def test_changing_the_project_select_navigates(page, client):
    """F59 D17: choosing a project navigates to that project's week; Whole factory covers all."""
    page.set_viewport_size(PHONE)
    open_page(page, client, "/reports/2026-10-19")
    page.wait_for_function(
        "() => document.querySelectorAll('[data-chart][data-drawn]').length === 8"
    )
    page.evaluate("() => document.fonts.ready")
    options = page.evaluate(
        """() => [...document.querySelectorAll('[data-reports-project-select] option')]
          .map((o) => ({value: o.value, text: o.text}))"""
    )
    assert len(options) >= 2
    # Choose TRAVEL
    travel_opt = next(o for o in options if o["value"] == TRAVEL)
    with page.expect_navigation():
        page.select_option("[data-reports-project-select]", travel_opt["value"])
    page.wait_for_function(
        "() => document.querySelectorAll('[data-chart][data-drawn]').length === 8"
    )
    parsed = page.url.split("?")
    path = parsed[0]
    assert path == "http://127.0.0.1:8765/reports/2026-10-19"
    assert "scope=" + TRAVEL in page.url
    selected = page.evaluate(
        """() => document.querySelector('[data-reports-project-select] option[selected]')
          .value"""
    )
    assert selected == TRAVEL
    # Now choose Whole factory
    whole_opt = next(o for o in options if o["value"] == "")
    with page.expect_navigation():
        page.select_option("[data-reports-project-select]", whole_opt["value"])
    page.wait_for_function(
        "() => document.querySelectorAll('[data-chart][data-drawn]').length === 8"
    )
    parsed = page.url.split("?")
    path = parsed[0]
    assert path == "http://127.0.0.1:8765/reports/2026-10-19"
    assert "scope=" not in page.url
    selected = page.evaluate(
        """() => document.querySelector('[data-reports-project-select] option[selected]')
          .value"""
    )
    assert selected == ""


def test_archived_first_in_owner_order_still_groups_correctly(client, tmp_path):
    """F59 D17: when an archived project is first in owner's order, active ones still come first."""
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    try:
        travel = metrics.upsert_project(conn, TRAVEL)
        metrics.upsert_project(conn, FACTORY)
        # Set travel's priority higher (lower number = higher priority)
        conn.execute("UPDATE projects SET priority = 1 WHERE name = ?", (TRAVEL,))
        conn.execute("UPDATE projects SET priority = 2 WHERE name = ?", (FACTORY,))
        t1 = metrics.upsert_milestone(conn, travel, "t1", ended=_at(10, 21, 12).isoformat())
        run = metrics.upsert_run(conn, travel, "20261019-090000")
        t2 = metrics.upsert_ticket(
            conn, travel, "t-02", milestone_id=t1, kind="lead", merged_by=OPUS, lines_changed=10
        )
        _job(conn, run, t2, "lead-ticket", OPUS, _at(10, 20, 11), 30, cost=1.0)
        metrics.set_project_paused(conn, TRAVEL, metrics.ARCHIVED)
    finally:
        conn.close()
    html = client.get("/reports/2026-10-19").text
    sel = re.search(r"<select[^>]*data-reports-project-select[^>]*>(.*?)</select>", html, re.S)
    assert sel
    group = sel[1]
    opts = re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)</option>', group)
    values = [o[0] for o in opts]
    texts = [o[1] for o in opts]
    # Active projects first, then archived
    assert values == ["", FACTORY, TRAVEL]
    assert texts == ["Whole factory", FACTORY, f"{TRAVEL} · archived"]
    assert group.count('<optgroup label="Archived">') == 1


# --- the lead tickets by model (f179-04, F179 D7) ----------------------------------------


@pytest.fixture
def london(monkeypatch):
    """A zone with a summer time, whatever the machine's own is."""
    monkeypatch.setenv("TZ", "Europe/London")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def _lead_weeks(tmp_path):
    """Lead tickets of difficulty 3, all merged. softfield: o-01 Opus $3 (week of 5 Oct),
    s-01 Sonnet $1 (12 Oct), s-02 Sonnet $0.50 (Monday 19 Oct 00:10). travel-companion: o-02
    Opus $2 (5 Oct), s-03 Sonnet $0.25 (Sunday 25 Oct 23:30, after summer time ended)."""
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        for project, key, agent, start, cost in (
            (FACTORY, "o-01", OPUS, _at(10, 6, 10), 3.0),
            (FACTORY, "s-01", SONNET, _at(10, 13, 10), 1.0),
            (FACTORY, "s-02", SONNET, _at(10, 19, 0, 10), 0.5),
            (TRAVEL, "o-02", OPUS, _at(10, 6, 11), 2.0),
            (TRAVEL, "s-03", SONNET, _at(10, 25, 23, 30), 0.25),
        ):
            found = metrics.upsert_project(conn, project)
            milestone = metrics.upsert_milestone(conn, found, "m1")
            run = metrics.upsert_run(conn, found, "20261005-090000")
            ticket = metrics.upsert_ticket(
                conn,
                found,
                key,
                milestone_id=milestone,
                kind="lead",
                merged_by=agent,
                commit="a" * 40,
                difficulty=3,
            )
            _job(conn, run, ticket, "lead-ticket", agent, start, 20, cost=cost)
    finally:
        conn.close()
    return queries.connect(path)


def _split(rows):
    return [(r.agent, r.tickets, r.dollars, r.would_have, r.saved) for r in rows]


def test_a_week_has_its_lead_tickets_by_model_and_the_week_before_its_own(london, tmp_path):
    found = week(_lead_weeks(tmp_path), [FACTORY], date(2026, 10, 19))
    assert _split(found.lead) == [(SONNET, 1, 0.5, 3.0, 2.5)]
    assert found.previous is not None
    assert _split(found.previous.lead) == [(SONNET, 1, 1.0, 3.0, 2.0)]


def test_a_week_of_two_projects_adds_their_lead_rows_by_agent_and_band(london, tmp_path):
    conn = _lead_weeks(tmp_path)
    [row] = week(conn, BOTH, date(2026, 10, 19)).lead
    assert (row.agent, row.band) == (SONNET, "difficulty 4 or below")
    assert (row.tickets, row.merged, row.first_time) == (2, 2, 2)
    # each project's would-have is its own Opus mean: $3 and $2
    assert (row.dollars, row.would_have, row.saved) == (0.75, 5.0, 4.25)
    # Sunday 25 Oct 23:30 is this week's, not the next one's
    assert week(conn, BOTH, date(2026, 10, 26)).lead == []


def test_a_week_with_no_lead_ticket_has_no_lead_rows(db):
    assert week(db, BOTH, date(2026, 10, 5)).lead == []
