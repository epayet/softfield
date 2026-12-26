"""The picker (ADR 22 item 2, f8 D2): which job runs next and why. It is pure, so no repo."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from runner import allowance
from runner.dispatch import (
    GROUPS,
    JOBS,
    LANE,
    SETUP,
    YOU_ASKED,
    FactoryPlan,
    Line,
    Pick,
    PlanLine,
    Queued,
    Ticket,
    Windows,
    group,
    held_by,
    is_skipped,
    is_starred,
    line_key,
    pick,
    picked_why,
    plan,
)

NOW = datetime(2026, 10, 5, 12, 0, tzinfo=UTC)
OPEN = Windows()  # nothing holds Claude back


def _row(kind: str, subject: str, *, minutes_ago: int = 10, not_before: datetime | None = None):
    created = (NOW - timedelta(minutes=minutes_ago)).isoformat()
    until = None if not_before is None else not_before.isoformat()
    return Queued(kind, subject, f"why {kind} {subject}", created, until)


def _lead(task_id: str, place: int = 0, **kw) -> Ticket:
    """A lead ticket at its card's ``place`` in the queue, 0 first (the line says place + 1)."""
    return Ticket(task_id, lead=True, place=place, **kw)


def _dev(task_id: str, place: int = 0, **kw) -> Ticket:
    return Ticket(task_id, lead=False, place=place, **kw)


def _week(used: float) -> allowance.Window:
    """Claude's week, a day before its reset, with 30% kept back for support roles."""
    resets = NOW + timedelta(days=1)
    return allowance.Window(
        "seven_day", "fixed", allowance.WEEK, resets, 1.0, used, reserve=0.3, measured=True
    )


def _order(lines) -> list[tuple[str, str]]:
    return [(line.pick.kind, line.pick.subject) for line in lines]


# --- today's order, first (ADR 22, Risk) ------------------------------------------------


def test_a_parked_escalation_past_its_reset_goes_before_a_ticket():
    """`_resume_support` runs before `_next_task`."""
    parked = _row("escalation", "f1-21", not_before=NOW - timedelta(minutes=1))
    got = pick([parked], [_lead("f1-22", 1)], OPEN, NOW)
    assert got == Pick("escalation", "f1-21", "why escalation f1-21")


def test_a_due_review_goes_before_the_next_ticket():
    """`work_queue` stops for `_due_review` before loading the ready tickets (f4-20)."""
    got = pick([_row("review", "f9")], [_dev("f10-01", 1), _lead("f10-02", 1)], OPEN, NOW)
    assert got is not None and (got.kind, got.subject) == ("review", "f9")


def test_lead_work_goes_before_a_developer_ticket():
    """ADR 16 item 2: lead work first, even past a developer ticket placed before it. The
    line says the place, not a number (F222 D7)."""
    got = pick([], [_dev("f8-07", 1), _lead("f8-02", 2)], OPEN, NOW)
    assert got == Pick("ticket", "f8-02", "place 3, lead ticket")


def test_developers_run_meanwhile_while_claude_is_limited():
    """`_next_task`: while a job is parked for a limit, only developer tickets run."""
    limited = Windows(limited_until=NOW + timedelta(hours=2))
    lines = plan([], [_lead("f8-02", 1), _dev("f8-07", 2)], limited, NOW)
    assert _order(lines) == [("ticket", "f8-02"), ("ticket", "f8-07")]
    assert lines[0].waits == "Claude is limited until Mon 5 Oct 14:00"
    assert lines[1].waits is None
    assert pick([], [_lead("f8-02", 1), _dev("f8-07", 2)], limited, NOW) == Pick(
        "ticket", "f8-07", "place 3, developer ticket"
    )


def test_at_the_weeks_reserve_a_lead_ticket_goes_when_nothing_else_can_and_support_jobs_go():
    """ADR 15 items 4 and 5, ADR 50 item 2: the reserve is the support roles'; a lead ticket
    goes after the developer tickets, as a gap filler."""
    windows = Windows(claude=(_week(0.75),))
    lines = plan([_row("checkpoint", "f8")], [_lead("f8-02"), _dev("f8-07")], windows, NOW)
    waits = {line.pick.subject: line.waits for line in lines}
    assert waits["f8"] is None
    assert waits["f8-02"] == "goes when nothing else can (Claude's week over its pace)"
    assert waits["f8-07"] is None


def test_a_full_week_or_5_hour_window_holds_a_lead_ticket_with_its_reason():
    """ADR 50 item 3: only Claude's real limit says "waits"."""
    week = plan([], [_lead("f8-02")], Windows(claude=(_week(1.0),)), NOW)
    assert week[0].waits is not None and "week 100% used" in week[0].waits
    resting = replace(_week(0.1), cooldown_until=NOW + timedelta(hours=3))
    assert plan([], [_lead("f8-02")], Windows(claude=(resting,)), NOW)[0].waits is not None
    five = allowance.Window("five_hour", "rolling", 5 * allowance.HOUR, NOW, 1.0, 0.8, reserve=0.25)
    assert plan([], [_lead("f8-02")], Windows(claude=(five,)), NOW)[0].waits == (
        "goes when nothing else can (Claude's 5-hour window over its pace)"
    )
    full = replace(five, used=1.0)
    waits = plan([], [_lead("f8-02")], Windows(claude=(full,)), NOW)[0].waits
    assert waits is not None and "5-hour window 100% used" in waits


def _week_at_33(used: float) -> allowance.Window:
    """Claude's week with its pace line at 33% now (0.7 × (2.3/7 + 1/7))."""
    resets = NOW + 4.7 * timedelta(days=1)
    return replace(_week(used), resets_at=resets)


def test_over_its_pace_line_a_lead_ticket_goes_when_nothing_else_can_and_says_so():
    """ADR 50 item 2: 65% is short of the reserve; the line only orders."""
    lines = plan([], [_lead("f8-02"), _dev("f8-07")], Windows(claude=(_week_at_33(0.65),)), NOW)
    waits = {line.pick.subject: line.waits for line in lines}
    assert waits == {
        "f8-02": "goes when nothing else can (Claude's week over its pace)",
        "f8-07": None,
    }


def test_in_the_weeks_last_10_percent_a_lead_ticket_may_use_the_whole_reserve():
    """ADR 44 item 2: the last 17 hours or so."""
    last = replace(_week(0.72), resets_at=NOW + timedelta(hours=16))
    assert pick([], [_lead("f8-02")], Windows(claude=(last,)), NOW) is not None
    full = replace(last, used=1.0)
    assert pick([], [_lead("f8-02")], Windows(claude=(full,)), NOW) is None


def test_over_the_line_a_planner_job_a_review_and_a_checkpoint_still_run():
    """ADR 44 items 4 and 5."""
    queued = [_row("planner", "f9"), _row("review", "f7"), _row("checkpoint", "f8")]
    lines = plan(queued, [_lead("f8-02")], Windows(claude=(_week_at_33(0.65),)), NOW)
    waits = {line.pick.subject: line.waits for line in lines}
    assert (waits["f9"], waits["f7"], waits["f8"]) == (None, None, None)
    assert waits["f8-02"] is not None


def test_over_the_line_a_ticket_parked_mid_work_goes_at_its_reset():
    """ADR 44 item 7: work already begun goes on, whatever the pace."""
    parked = _lead("f8-02", not_before=NOW - timedelta(minutes=1))
    assert pick([], [parked], Windows(claude=(_week_at_33(0.65),)), NOW) == Pick(
        "ticket", "f8-02", "place 1, lead ticket, its reset has passed"
    )


def test_the_owners_switch_lets_a_lead_ticket_use_the_reserve():
    windows = Windows(claude=(_week(0.75),), reserves=frozenset({"seven_day"}))
    got = pick([], [_lead("f8-02"), _dev("f8-07")], windows, NOW)
    assert got is not None and got.subject == "f8-02"


def test_support_jobs_wait_while_claude_is_limited_too():
    limited = Windows(limited_until=NOW + timedelta(hours=2))
    lines = plan([_row("escalation", "f1-21")], [], limited, NOW)
    assert lines[0].waits == "Claude is limited until Mon 5 Oct 14:00"
    assert pick([_row("escalation", "f1-21")], [], limited, NOW) is None


def test_a_parked_ticket_past_its_reset_goes_before_other_tickets():
    """`_next_task`: due parked tickets go first."""
    parked = _dev("f8-07", 5, not_before=NOW - timedelta(minutes=1))
    got = pick([], [_lead("f8-02", 1), parked], OPEN, NOW)
    assert got == Pick("ticket", "f8-07", "place 6, developer ticket, its reset has passed")


# --- D2's order --------------------------------------------------------------------------


def test_every_kind_queued_comes_out_in_d2s_order():
    queued = [
        _row("review", "f7", minutes_ago=50),
        _row("checkpoint", "f8", minutes_ago=40),
        _row("last-attempt", "f8-05", minutes_ago=30),
        _row("escalation", "f8-04", minutes_ago=20),
        _row("planner", "f9", minutes_ago=10),
    ]
    tickets = [_dev("f8-07", 1), _lead("f8-02", 2)]
    lines = plan(queued, tickets, OPEN, NOW)
    assert _order(lines) == [
        ("planner", "f9"),
        ("escalation", "f8-04"),
        ("last-attempt", "f8-05"),
        ("checkpoint", "f8"),
        ("review", "f7"),
        ("ticket", "f8-02"),
        ("ticket", "f8-07"),
    ]
    assert all(line.waits is None for line in lines)
    assert lines[0].pick.reason == "why planner f9"
    assert pick(queued, tickets, OPEN, NOW) == lines[0].pick


def test_the_same_kind_goes_by_age():
    queued = [_row("checkpoint", "new", minutes_ago=1), _row("checkpoint", "old", minutes_ago=9)]
    assert _order(plan(queued, [], OPEN, NOW)) == [("checkpoint", "old"), ("checkpoint", "new")]


def test_tickets_keep_the_run_order_they_are_given_within_lead_and_developer():
    """The caller orders them as `pick_next` does (place, milestone, id)."""
    tickets = [_dev("f8-07", 1), _lead("f8-03", 1), _dev("f8-06", 2), _lead("f8-02", 2)]
    assert [line.pick.subject for line in plan([], tickets, OPEN, NOW)] == [
        "f8-03",
        "f8-02",
        "f8-07",
        "f8-06",
    ]


def test_a_row_not_before_a_future_time_is_skipped_and_says_until_when():
    parked = _row("escalation", "f1-21", not_before=NOW + timedelta(hours=3))
    lines = plan([parked], [_dev("f8-07")], OPEN, NOW)
    assert _order(lines) == [("escalation", "f1-21"), ("ticket", "f8-07")]
    assert lines[0].waits == "waits until Mon 5 Oct 15:00"
    assert pick([parked], [_dev("f8-07")], OPEN, NOW) == Pick(
        "ticket", "f8-07", "place 1, developer ticket"
    )


def test_a_parked_ticket_before_its_reset_is_skipped_and_says_until_when():
    parked = _lead("f8-02", 1, not_before=NOW + timedelta(hours=3))
    lines = plan([], [parked], OPEN, NOW)
    assert lines[0].waits == "waits until Mon 5 Oct 15:00"
    assert pick([], [parked], OPEN, NOW) is None


def test_a_ticket_that_waits_is_never_picked_and_keeps_its_reason():
    waiting = _dev("f8-07", 1, waits="waiting on f8-06")
    lines = plan([], [waiting, _dev("f8-08", 2)], OPEN, NOW)
    assert [line.waits for line in lines] == ["waiting on f8-06", None]
    got = pick([], [waiting, _dev("f8-08", 2)], OPEN, NOW)
    assert got is not None and got.subject == "f8-08"


def test_an_unknown_kind_is_listed_last_and_never_picked():
    lines = plan([_row("mystery", "x"), _row("review", "f7")], [_dev("f8-07")], OPEN, NOW)
    assert _order(lines)[-1] == ("mystery", "x")
    assert lines[-1].waits == "unknown kind of job"


def test_a_queued_setup_goes_in_the_planners_place_and_waits_for_the_resume():
    """F122 D3, ADR 48 item 4: after the owner's planner messages, before every other job.
    ADR 54 item 1: the owner's pause holds it, as it holds the planner."""
    queued = [_row("escalation", "f8-01"), _row(SETUP, "m1"), _row("planner", "f7#1")]
    lines = plan(queued, [_dev("f8-07")], OPEN, NOW)
    assert [(line.pick.kind, line.pick.subject) for line in lines] == [
        ("planner", "f7#1"),
        (SETUP, "m1"),
        ("escalation", "f8-01"),
        ("ticket", "f8-07"),
    ]
    picked = pick([_row(SETUP, "m1")], [_dev("f8-07")], OPEN, NOW)
    assert picked is not None and picked.kind == SETUP
    paused = plan(queued[:2], [], OPEN, NOW, paused=True)
    assert [(line.pick.kind, line.waits) for line in paused] == [
        (SETUP, "waits for your resume"),
        ("escalation", "paused by you"),
    ]
    assert pick(queued[:2], [], OPEN, NOW, paused=True) is None


def test_a_new_projects_setup_is_grouped_with_the_fast_lane():
    """F277 D4: only while its project is being set up, and whether or not it can go."""
    for waits in (None, "waits for your resume"):
        line = Line(Pick(SETUP, "m1", "its setup"), waits)
        assert group(line, lane=set(), setting_up=True) == LANE
    assert group(Line(Pick(SETUP, "m1", "its setup"), None), lane=set()) == JOBS
    reply = Line(Pick("planner", "f7#1", "why"), None)
    assert group(reply, lane=set(), setting_up=True) == JOBS


def test_nothing_queued_and_no_ticket_picks_nothing():
    assert plan([], [], OPEN, NOW) == []
    assert pick([], [], OPEN, NOW) is None


def test_while_the_owner_pauses_every_line_waits_and_nothing_is_picked():
    """ADR 22 item 5 (f5-18): pause is a state of the pick, whatever each job waited for."""
    queued = [_row("checkpoint", "f8"), _row("escalation", "f8-04"), _row("mystery", "x")]
    tickets = [_lead("f8-02", 1), _dev("f8-07", 2), _dev("f8-08", 3, waits="waiting on f8-06")]
    limited = Windows(limited_until=NOW + timedelta(hours=2))
    for windows in (OPEN, limited):
        lines = plan(queued, tickets, windows, NOW, paused=True)
        assert _order(lines) == _order(plan(queued, tickets, windows, NOW))  # the same order
        assert [line.waits for line in lines] == ["paused by you"] * 6
        assert pick(queued, tickets, windows, NOW, paused=True) is None
    assert pick(queued, tickets, OPEN, NOW, paused=False) is not None


def test_a_ticket_waiting_for_its_gates_goes_right_after_the_planner_jobs():
    """bug-04: its gates take about 5 minutes and no model, and main moving on throws its
    finished work away."""
    queued = [_row("review", "f7"), _row("escalation", "f8-04"), _row("planner", "f9")]
    tickets = [_lead("f8-02", 1), _dev("f8-07", 5, regate=True)]
    lines = plan(queued, tickets, OPEN, NOW)
    assert _order(lines) == [
        ("planner", "f9"),
        ("ticket", "f8-07"),
        ("escalation", "f8-04"),
        ("review", "f7"),
        ("ticket", "f8-02"),
    ]
    assert lines[1].pick.reason == "its gates wait, developer ticket"
    assert pick(queued[:2], tickets, OPEN, NOW) == lines[1].pick


def test_a_regate_ticket_never_waits_for_claude_but_waits_for_what_holds_it():
    limited = Windows(limited_until=NOW + timedelta(hours=2))
    held = _lead("f8-02", 1, regate=True)
    assert pick([], [held], limited, NOW) == Pick("ticket", "f8-02", "its gates wait, lead ticket")
    assert pick([], [replace(held, waits="paused")], limited, NOW) is None
    assert pick([], [held], OPEN, NOW, paused=True) is None


def test_while_the_owner_pauses_a_planner_job_waits_for_their_resume():
    """ADR 54 item 1 (amends ADR 22 item 5's ⚑, f6-14): while paused nothing starts, planning
    too: the folder is the owner's. A planner row says so in its own words (item 4)."""
    queued = [_row("checkpoint", "f8"), _row("escalation", "f8-04"), _row("planner", "f6/1")]
    tickets = [_lead("f8-02", 1), _dev("f8-07", 2)]
    lines = plan(queued, tickets, OPEN, NOW, paused=True)
    waits = {line.pick.subject: line.waits for line in lines}
    assert waits == {
        "f6/1": "waits for your resume",
        "f8-04": "paused by you",
        "f8": "paused by you",
        "f8-02": "paused by you",
        "f8-07": "paused by you",
    }
    assert _order(lines) == _order(plan(queued, tickets, OPEN, NOW))  # the same order
    assert pick(queued, tickets, OPEN, NOW, paused=True) is None
    # Whatever it waited for before: a row parked for a limit, or Claude limited
    parked = _row("planner", "f6/2", not_before=NOW + timedelta(hours=3))
    [line] = plan([parked], [], OPEN, NOW, paused=True)
    assert line.waits == "waits for your resume"
    assert pick([_row("planner", "f6/1")], [], OPEN, NOW, paused=True) is None


def test_a_projects_own_pause_or_archive_still_lets_its_planning_go():
    """F124 D1, F262 D3: the owner pauses or archives one project to plan it; ADR 54 changes
    only the factory's pause."""
    queued = [_row("escalation", "f8-04"), _row("planner", "f6/1")]
    for hold in ("paused by you", "archived"):
        lines = plan(queued, [], OPEN, NOW, paused=True, hold=hold, planning=True)
        assert [line.waits for line in lines] == [None, hold]
        got = pick(queued, [], OPEN, NOW, paused=True, hold=hold, planning=True)
        assert got == Pick("planner", "f6/1", "why planner f6/1")


# --- The fast lane (ADR 35) --------------------------------------------------------------

LANE_QUEUE = [
    _row("review", "f7", minutes_ago=50),
    _row("checkpoint", "f8", minutes_ago=40),
    _row("last-attempt", "f8-05", minutes_ago=30),
    _row("escalation", "f8-04", minutes_ago=20),
    _row("planner", "f9", minutes_ago=10),
]


def test_a_fast_lane_ticket_goes_before_the_planner_a_checkpoint_and_a_review():
    """ADR 35 item 2: before everything, a parked ticket whose reset has passed included."""
    parked = _dev("f8-07", 1, not_before=NOW - timedelta(minutes=1))
    tickets = [parked, _lead("f8-02", 2), _dev("f172-01", 50)]
    got = pick(LANE_QUEUE, tickets, OPEN, NOW, first={"f172-01"})
    assert got == Pick("ticket", "f172-01", "fast lane, place 51, developer ticket")
    lines = plan(LANE_QUEUE, tickets, OPEN, NOW, first={"f172-01"})
    assert _order(lines)[0] == ("ticket", "f172-01")
    assert len(lines) == 8


def test_a_last_attempt_or_escalation_for_a_lane_ticket_goes_with_it():
    """ADR 35 item 2: it is that ticket's own work; one for another ticket keeps its place."""
    lines = plan(LANE_QUEUE, [_lead("f8-02", 2)], OPEN, NOW, first={"f8-05", "f8-02"})
    assert _order(lines) == [
        ("last-attempt", "f8-05"),
        ("ticket", "f8-02"),
        ("planner", "f9"),
        ("escalation", "f8-04"),
        ("checkpoint", "f8"),
        ("review", "f7"),
    ]
    got = pick(LANE_QUEUE, [], OPEN, NOW, first={"f8-05"})
    assert got == Pick("last-attempt", "f8-05", "why last-attempt f8-05")


def test_a_lane_cards_review_goes_before_every_other_job_and_ticket():
    """F242 D1: the review whose subject is in ``first`` is a lane row; others keep their place."""
    queued = [*LANE_QUEUE, _row("review", "f191-card", minutes_ago=1)]
    tickets = [_lead("f8-02", 2), _dev("f9-01", 3)]
    lines = plan(queued, tickets, OPEN, NOW, first={"f191-card"})
    assert _order(lines)[0] == ("review", "f191-card")
    assert _order(lines)[1:] == _order(plan(LANE_QUEUE, tickets, OPEN, NOW))
    got = pick(queued, tickets, OPEN, NOW, first={"f191-card"})
    assert got == Pick("review", "f191-card", "why review f191-card")


def test_a_lane_cards_checkpoint_goes_before_the_planner_and_other_jobs():
    """F329 D4: the checkpoint whose subject is in ``first`` is a lane row; others keep their
    place, after the planner's jobs."""
    tickets = [_lead("f8-02", 2)]
    lines = plan(LANE_QUEUE, tickets, OPEN, NOW, first={"f8"})
    assert _order(lines)[0] == ("checkpoint", "f8")
    today = _order(plan(LANE_QUEUE, tickets, OPEN, NOW))
    assert _order(lines)[1:] == [o for o in today if o != ("checkpoint", "f8")]
    assert pick(LANE_QUEUE, tickets, OPEN, NOW, first={"f8"}) == Pick(
        "checkpoint", "f8", "why checkpoint f8"
    )
    assert group(lines[0], lane={"f8"}) == LANE
    assert _order(plan(LANE_QUEUE, tickets, OPEN, NOW, first={"f7-card"}))[0] == ("planner", "f9")


def test_inside_the_lane_the_order_the_caller_gives():
    """ADR 35 item 3: the board's order (`pick_next`'s), not lead before developer."""
    tickets = [_dev("f90-01", 3), _lead("f142-01", 9), _lead("f8-02", 1)]
    lines = plan([], tickets, OPEN, NOW, first={"f90-01", "f142-01"})
    assert [line.pick.subject for line in lines] == ["f90-01", "f142-01", "f8-02"]


def test_without_a_lane_the_lines_are_todays():
    queued = [*LANE_QUEUE, _row("mystery", "x")]
    tickets = [
        _dev("f8-07", 1),
        _lead("f8-02", 2),
        _dev("f8-09", 5, regate=True),
        _dev("f8-08", 4, not_before=NOW - timedelta(minutes=1)),
    ]
    assert plan(queued, tickets, OPEN, NOW, first=()) == plan(queued, tickets, OPEN, NOW)


def test_a_lane_lead_ticket_waits_for_a_real_limit_and_the_line_goes_on():
    """ADR 35 items 4 and 5: both reserves, but not a limit; a developer ticket goes meanwhile."""
    limited = Windows(limited_until=NOW + timedelta(hours=2))
    tickets = [_lead("f172-01", 9), _dev("f8-07", 2)]
    lines = plan([], tickets, limited, NOW, first={"f172-01"})
    assert lines[0].waits == "Claude is limited until Mon 5 Oct 14:00"
    got = pick([], tickets, limited, NOW, first={"f172-01"})
    assert got is not None and got.subject == "f8-07"
    at_reserve = Windows(claude=(_week(0.75),))
    assert pick([], tickets, at_reserve, NOW, first={"f172-01"}) == Pick(
        "ticket", "f172-01", "fast lane, place 10, lead ticket"
    )


def test_while_the_owner_pauses_the_lane_and_the_planner_wait():
    """ADR 35 item 5: the pause stays the owner's one stop; ADR 54 item 1: the planner too."""
    tickets = [_lead("f172-01", 9)]
    lines = plan(LANE_QUEUE, tickets, OPEN, NOW, paused=True, first={"f172-01", "f8-05"})
    waits = {line.pick.subject: line.waits for line in lines}
    assert waits["f172-01"] == "paused by you" and waits["f9"] == "waits for your resume"
    assert pick(LANE_QUEUE, tickets, OPEN, NOW, paused=True, first={"f172-01", "f8-05"}) is None


# --- A starred thread's reply goes first among the replies (F333 D2) ---------------------

STAR_QUEUE = [
    _row("review", "f7", minutes_ago=60),
    _row("planner", "f9#1", minutes_ago=50),
    _row(SETUP, "m1", minutes_ago=45),
    _row("planner", "f10#2", minutes_ago=40),
    _row("escalation", "f8-04", minutes_ago=35),
    _row("planner", "f333-star-it#3", minutes_ago=30),
    _row("planner", "f10#4", minutes_ago=20),
]


def test_a_starred_threads_replies_go_before_the_other_planning_rows():
    """F333 D2: starred first, each part in today's order; a subject is matched on its short
    key, a whole key's too; the other lines and the fast lane keep their places."""
    tickets = [_dev("f8-05"), _dev("f172-01", 9)]
    today = _order(plan(STAR_QUEUE, tickets, OPEN, NOW, first={"f172-01"}))
    starred = plan(STAR_QUEUE, tickets, OPEN, NOW, first={"f172-01"}, starred={"f10", "f333"})
    assert _order(starred) == [
        ("ticket", "f172-01"),
        ("planner", "f10#2"),
        ("planner", "f333-star-it#3"),
        ("planner", "f10#4"),
        ("planner", "f9#1"),
        (SETUP, "m1"),
        *today[6:],
    ]
    assert today[:6] == [
        ("ticket", "f172-01"),
        ("planner", "f9#1"),
        ("planner", "f10#2"),
        ("planner", "f333-star-it#3"),
        ("planner", "f10#4"),
        (SETUP, "m1"),
    ]
    assert _order(plan(STAR_QUEUE, tickets, OPEN, NOW, first={"f172-01"}, starred=set())) == today


def test_a_starred_setup_reply_goes_before_the_other_planning_rows():
    """F333 D2: setup is a planning row, so a starred setup thread goes ahead of the planner
    rows; among starred rows today's order holds; the other lines and the lane don't move."""
    tickets = [_dev("f8-05"), _dev("f172-01", 9)]
    today = _order(plan(STAR_QUEUE, tickets, OPEN, NOW, first={"f172-01"}))
    setup_only = plan(STAR_QUEUE, tickets, OPEN, NOW, first={"f172-01"}, starred={"m1"})
    assert _order(setup_only) == [
        ("ticket", "f172-01"),
        (SETUP, "m1"),
        ("planner", "f9#1"),
        ("planner", "f10#2"),
        ("planner", "f333-star-it#3"),
        ("planner", "f10#4"),
        *today[6:],
    ]
    both = plan(STAR_QUEUE, tickets, OPEN, NOW, first={"f172-01"}, starred={"f10", "m1"})
    assert _order(both) == [
        ("ticket", "f172-01"),
        ("planner", "f10#2"),
        ("planner", "f10#4"),
        (SETUP, "m1"),
        ("planner", "f9#1"),
        ("planner", "f333-star-it#3"),
        *today[6:],
    ]
    assert today[6:] and all(kind not in ("planner", SETUP) for kind, _ in today[6:])
    assert pick(STAR_QUEUE, [], OPEN, NOW, starred={"m1"}) == Pick(SETUP, "m1", "why setup m1")


def test_only_a_planning_row_of_a_starred_thread_is_starred():
    """F333 D2, D4: the one rule the runner's order and the Queue page's star share."""
    assert is_starred("planner", "f10#2", {"f10"})
    assert is_starred("planner", "F10-a-card#2", {"f10"})
    assert is_starred(SETUP, "m1", {"m1"})
    assert not is_starred("planner", "f100#2", {"f10"})
    assert not is_starred("ticket", "f10-01-a", {"f10"})
    assert not is_starred("checkpoint", "f10-a-card", {"f10"})


def test_the_pick_takes_a_starred_reply_first():
    """F333 D2: `work_queue`'s pick passes the starred threads on."""
    assert pick(STAR_QUEUE, [], OPEN, NOW) == Pick("planner", "f9#1", "why planner f9#1")
    got = pick(STAR_QUEUE, [], OPEN, NOW, starred={"f10"})
    assert got == Pick("planner", "f10#2", "why planner f10#2")


# --- The job the owner skipped goes last, once (F381 D4) ----------------------------------


def test_a_skipped_ticket_goes_after_everything_else_that_can_go():
    """F381 D4: the next line in the order runs; the rest keep their order."""
    tickets = [_dev("f8-05"), _dev("f8-06"), _dev("f8-07", waits="waiting on f8-06")]
    today = _order(plan([], tickets, OPEN, NOW))
    skipped = plan([], tickets, OPEN, NOW, skipped="f8-05")
    assert _order(skipped) == [today[1], today[2], today[0]]
    assert pick([], tickets, OPEN, NOW, skipped="f8-05") == Pick(
        "ticket", "f8-06", "place 1, developer ticket"
    )


def test_a_plant_just_applied_goes_before_the_skipped_ticket_anyway():
    """F381 D4: the planner's reply to a plant goes before any ticket, skipped or not."""
    queued = [_row("planner", "f400#9")]
    assert pick(queued, [_dev("f8-05")], OPEN, NOW, skipped="f8-05") == Pick(
        "planner", "f400#9", "why planner f400#9"
    )


def test_with_nothing_else_to_run_the_skipped_ticket_goes_on():
    tickets = [_dev("f8-05"), _dev("f8-06", waits="waiting on f8-05")]
    assert pick([], tickets, OPEN, NOW, skipped="f8-05") == Pick(
        "ticket", "f8-05", "place 1, developer ticket"
    )


def test_a_skipped_queued_job_and_a_tickets_own_work_are_passed_over():
    """A job by its kind and subject (`session.in_flight_key`); a ticket's own last attempt or
    escalation by the ticket's id; nothing else matches."""
    queued = [_row("planner", "f9#1", minutes_ago=20), _row("planner", "f10#2")]
    assert pick(queued, [], OPEN, NOW, skipped="planner · f9#1") == Pick(
        "planner", "f10#2", "why planner f10#2"
    )
    assert is_skipped(Pick("escalation", "f8-05", ""), "f8-05")
    assert is_skipped(Pick("last-attempt", "f8-05", ""), "f8-05")
    assert not is_skipped(Pick("checkpoint", "f8-05", ""), "f8-05")
    assert not is_skipped(Pick("ticket", "f8-05", ""), None)


# --- The factory's plan (F279 D2, D3) ----------------------------------------------------


def test_each_line_has_its_group_in_the_factorys_order():
    """F279 D3: the lane, the queued jobs, the tickets that can go, then those that wait. A lead
    ticket over the pace line goes when nothing else can: it can go, so it is in ``go``."""
    windows = Windows(claude=(_week_at_33(0.65),))
    tickets = [_lead("f8-02"), _dev("f8-07"), _dev("f8-08", waits="waiting on f8-06")]
    lines = plan(
        [_row("checkpoint", "f8")], [*tickets, _dev("f9-01", 9)], windows, NOW, first={"f9-01"}
    )
    groups = {line.pick.subject: group(line, lane={"f9-01"}) for line in lines}
    assert groups == {"f9-01": "lane", "f8": "jobs", "f8-02": "go", "f8-07": "go", "f8-08": "waits"}
    assert [GROUPS.index(g) for g in groups.values()] == sorted(
        GROUPS.index(g) for g in groups.values()
    )
    limited = plan([], [_lead("f8-02")], Windows(limited_until=NOW + timedelta(hours=1)), NOW)
    assert group(limited[0], lane=set()) == "waits"
    assert group(limited[0], lane=set(), chosen=True) == "go"  # what the pick takes can go


def test_a_queued_job_that_waits_is_in_waits_whatever_it_waits_for():
    """F355 D1: "Jobs go before any ticket" lists only the jobs that can go."""
    later = NOW + timedelta(hours=3)
    limited = Windows(limited_until=later)
    held = (
        plan([_row("escalation", "f1-21", not_before=later)], [], OPEN, NOW),
        plan([_row("checkpoint", "f8")], [], limited, NOW),
        plan([_row("review", "f7")], [], OPEN, NOW, paused=True),
    )
    for [line] in held:
        assert line.waits is not None
        assert group(line, lane=set()) == "waits"
    [free] = plan([_row("review", "f7")], [], OPEN, NOW)
    assert group(free, lane=set()) == "jobs"
    [in_lane] = plan([_row("review", "f7")], [], limited, NOW, first={"f7"})
    assert in_lane.waits is not None
    assert group(in_lane, lane={"f7"}) == LANE


def test_the_factorys_plan_and_its_lines_are_plain_values():
    """F279 D2: what the runner stores and the dry run prints."""
    line = PlanLine(
        "softfield", "ticket", "f8-07", "Its goal", "developer", "go", None, "place 1", "f8"
    )
    assert (line.early_for, line.preflight) == (None, ())
    factory = FactoryPlan(NOW, 0, "Your board's order, the lead and developers alike", (), (line,))
    assert factory.next_up == "nothing"
    assert replace(factory, picked=None).lines == (line,)


def test_why_a_job_was_picked_is_its_own_line_and_the_nearest_that_waited_above_it():
    """F298 D4: found by the job, not the plan's index (the owner's skip passes one over); a line
    above that could go, or one below, isn't among those that waited."""

    def line(subject: str, waits: str | None, project: str = "softfield") -> PlanLine:
        return PlanLine(project, "ticket", subject, "", "lead", "go", waits, f"why {subject}", "f8")

    lines = (
        line("f8-01", "w1"),
        line("f8-02", "w2"),
        line("f8-03", None),
        line("f8-04", "w4", "coucou"),
        line("f8-05", "w5"),
        line("f8-06", None),
        line("f8-07", "w7"),
    )
    factory = FactoryPlan(NOW, 2, "Your board's order", (), lines)
    assert picked_why(factory, "softfield", Pick("ticket", "f8-06", "place 6")) == {
        "sentence": "Your board's order",
        "reason": "why f8-06",
        "passed": [
            {"project": "softfield", "kind": "ticket", "subject": "f8-05", "waits": "w5"},
            {"project": "coucou", "kind": "ticket", "subject": "f8-04", "waits": "w4"},
            {"project": "softfield", "kind": "ticket", "subject": "f8-02", "waits": "w2"},
        ],
    }
    assert picked_why(factory, "coucou", Pick("ticket", "f8-06", "")) is None  # another project's
    asked = picked_why(factory, "softfield", Pick("ticket", "f8-06", YOU_ASKED))
    assert asked is not None and asked["reason"] == "you pressed Run this now"  # F415 D8


def test_only_what_holds_the_fast_lane_holds_a_row_the_owner_runs_now():
    """F415 D5: Claude's pace doesn't; its real limit and a dependency do."""
    [over] = plan([], [_lead("f8-02")], Windows(claude=(_week_at_33(0.65),)), NOW)
    assert over.waits is not None and held_by(over.waits) is None
    [full] = plan([], [_lead("f8-02")], Windows(claude=(_week_at_33(1.0),)), NOW)
    assert full.waits is not None and held_by(full.waits) == full.waits
    assert held_by("waiting on f8-06") == "waiting on f8-06"
    assert held_by(None) is None


def test_a_line_is_named_by_its_ticket_or_its_kind_and_subject():
    assert line_key("ticket", "f8-02") == "f8-02"
    assert line_key("planner", "f10#1602") == "planner · f10#1602"
