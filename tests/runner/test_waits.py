"""How the runner waits on Claude's limits (`runner/waits.py`), on a real temporary git repo
with Claude faked: the hold, parking a review and waiting for room."""

from dataclasses import replace
from datetime import datetime, timedelta

import pytest

from runner import allowance, dispatch, session, waits
from runner.config import Config
from tests.runner.conftest import THURSDAY
from tests.runner.test_loop import (
    FIVE_RESETS,
    LAST_TRY,
    LINE_33,
    LINE_47,
    MONDAY,
    _claude_alone,
    _claude_at,
    _config,
    _f9_review_due,
    _switch_on,
    _week_read,
)


def test_over_the_line_a_planner_job_a_review_and_a_checkpoint_may_start(repo, fake_clock):
    """ADR 44 items 4 and 5: `claude_hold` is what holds them as they start."""
    _week_read(repo, 0.65, LINE_33)
    s = session.open_session(_config(repo))
    assert waits.claude_hold(s, THURSDAY) is None
    session.close_session(s)


def test_at_80_percent_claude_holds_no_support_job_but_at_100_or_resting_it_does(repo, fake_clock):
    """ADR 50 items 3 and 4: a review, a direction, an escalation and a checkpoint all start
    through `claude_hold`; the 5-hour mark doesn't hold them, the real limit does."""
    _claude_at(repo, 0.80)
    s = session.open_session(_config(repo))
    assert waits.claude_hold(s, THURSDAY) is None
    session.close_session(s)
    _claude_at(repo, 1.0, age=timedelta(minutes=1))
    s = session.open_session(_config(repo))
    hold = waits.claude_hold(s, THURSDAY)
    assert hold is not None and not hold.five_hour and hold.until >= FIVE_RESETS
    session.close_session(s)


def test_at_the_5_hour_mark_no_cards_review_parks(repo, fake_clock):
    """ADR 50 item 3 (it replaces F242 D3's two reserves for the lane card only)."""
    _claude_at(repo, 0.80)
    _f9_review_due(repo, fast_lane=True)
    s = session.open_session(_config(repo), None)
    assert waits.park_review(s, "f9") is False
    assert waits.park_review(s, "f10") is False
    session.close_session(s)


def test_the_5_hour_switch_lets_the_review_go_at_once(repo, fake_clock, at_the_keyboard):
    _claude_at(repo, 0.80)
    _switch_on(repo, "five_hour")
    waits.wait_for_room(session.open_session(_config(repo)), "the review")
    assert fake_clock[0] == THURSDAY


def test_at_80_percent_a_named_milestones_review_doesnt_wait(repo, fake_clock, at_the_keyboard):
    """ADR 50 item 3: `runner milestone`'s `wait_for_room` returns at once, switch off."""
    _claude_at(repo, 0.80)
    waits.wait_for_room(session.open_session(_config(repo)), "the review")
    assert fake_clock[0] == THURSDAY


def test_a_review_parked_for_a_real_limit_keeps_lead_work_from_claude(repo, fake_clock):
    """A review parked at the window's real limit is a limit, as a parked checkpoint is."""
    _claude_at(repo, 1.0)
    s = session.open_session(_config(repo))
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
