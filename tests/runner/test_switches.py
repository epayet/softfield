"""The owner's reserve switches and pauses taken from their requests, at a pick and during a
wait."""

from datetime import UTC, datetime, timedelta

import pytest

from runner import metrics, session, switches
from runner.state import State, load_state, save_state
from tests.runner.test_requests import (
    CANCEL,
    NOW,
    _apply,
    _ask,
    _db,
    _idea,
    _item,
    _items,
    _pauses,
    _request,
)


@pytest.mark.parametrize("switch", ["week", "five_hour"])
def test_a_reserve_request_turns_its_switch_on_for_24_hours_and_off(repo, switch):
    """ADR 22 item 4, f8 D4: the switch is kept in state.json, with the time it went on."""
    state = State()
    asked = _ask(repo, "reserve", switch, "on")
    [line] = _apply(repo, state)
    assert line.startswith(f"reserve {switch}: ") and "on until Fri 12:00" in line
    assert state.switches == {switch: NOW.isoformat()}
    assert _request(repo, asked) == (NOW.isoformat(), line.split(": ", 1)[1])
    assert session.switch_on(state, switch, NOW + timedelta(hours=23, minutes=59))
    assert not session.switch_on(state, switch, NOW + timedelta(hours=24))
    other = {"week": "five_hour", "five_hour": "week"}[switch]
    assert not session.switch_on(state, other, NOW)  # one switch per window
    _ask(repo, "reserve", switch, "off")
    [line] = _apply(repo, state)
    assert line.endswith("is off") and state.switches == {}


def test_turning_a_switch_on_again_starts_its_24_hours_again(repo):
    state = State(switches={"week": (NOW - timedelta(hours=20)).isoformat()})
    _ask(repo, "reserve", "week", "on")
    _apply(repo, state)
    assert state.switches == {"week": NOW.isoformat()}


def test_an_old_5_hour_answer_is_an_unknown_request_and_sets_no_switch(repo):
    """f8-10: the reserve switches replace f5-10's Yes and No; one still open is finished."""
    asked = _ask(repo, "five_hour", value="yes")
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.find_project(conn, repo.name)
        assert project is not None
        assert switches.take_switches(conn, project, State(), NOW) == []  # not a switch now
    finally:
        conn.close()
    state = State()
    assert _apply(repo, state) == ["five_hour yes: unknown request: five_hour"]
    assert _request(repo, asked) == (NOW.isoformat(), "unknown request: five_hour")
    assert state.switches == {}


@pytest.mark.parametrize(
    ("switch", "answered"),
    [
        ("week", {("reserve", "m1-01-lead"), ("reserve", "week")}),
        ("five_hour", {("five-hour", "m1-02-lead"), ("reserve", "five_hour")}),
    ],
)
def test_turning_a_switch_on_answers_the_items_that_wait_for_it(repo, switch, answered):
    """ADR 22 item 4: each ticket's item names the switch that lets it run."""
    for kind, subject in (
        ("reserve", "m1-01-lead"),
        ("reserve", "week"),
        ("five-hour", "m1-02-lead"),
        ("reserve", "five_hour"),
    ):
        _item(repo, kind, subject)
    parked = State(parked={"m1-01-lead": {"kind": "reserve"}, "m1-02-lead": {"kind": "five-hour"}})
    _ask(repo, "reserve", switch, "on")
    _apply(repo, parked)
    resolved = {(kind, subject) for kind, subject, _, open_ in _items(repo) if not open_}
    assert resolved == answered


def test_a_wait_takes_only_the_switches_and_leaves_the_rest_for_the_pick(repo):
    """While the run sleeps for the owner's 25% it takes the switches alone: a queue or a
    sign-off commits, and waits for the pick."""
    asked = _ask(repo, "reserve", "five_hour", "on")
    _ask(repo, "queue", "m4-12-a")
    conn = metrics.open_db(_db(repo))
    project = metrics.find_project(conn, repo.name)
    assert project is not None
    state = State()
    try:
        [line] = switches.take_switches(conn, project, state, NOW)
        assert switches.take_switches(conn, project, state, NOW) == []
        assert [r["kind"] for r in metrics.open_requests(conn, project)] == ["queue"]
    finally:
        conn.close()
    assert _request(repo, asked) == (NOW.isoformat(), line.split(": ", 1)[1])
    assert session.switch_on(state, "five_hour", NOW)


# --- pause and resume (ADR 22 item 5, f5-18) --------------------------------------------------


def test_a_pause_stored_in_utc_answers_in_local_time(repo, paris):
    state = State()
    _ask(repo, "pause")
    _apply(repo, state, datetime(2026, 10, 29, 8, 0, tzinfo=UTC))
    _ask(repo, "pause")
    again = datetime(2026, 10, 29, 8, 5, tzinfo=UTC)
    assert _apply(repo, state, again) == ["pause: already paused, since 09:00"]
    assert state.owner_pause == "2026-10-29T08:00:00+00:00"


def test_a_pause_request_holds_the_runner_until_a_resume_request(repo):
    state = State()
    paused = _ask(repo, "pause")
    assert _apply(repo, state) == ["pause: paused: nothing runs until you resume"]
    assert state.owner_pause == NOW.isoformat() and state.paused_until is None
    assert _request(repo, paused) == (NOW.isoformat(), "paused: nothing runs until you resume")
    # Paused again: still since the first, which is when the line stopped.
    _ask(repo, "pause")
    later = NOW + timedelta(minutes=5)
    assert _apply(repo, state, later) == ["pause: already paused, since 12:00"]
    assert state.owner_pause == NOW.isoformat()
    assert _pauses(repo) == [(NOW.isoformat(), None)]  # open: "Stopped for you" while it holds
    resumed = _ask(repo, "resume")
    end = NOW + timedelta(minutes=20)
    assert _apply(repo, state, end) == ["resume: resumed"]
    assert state.owner_pause is None
    assert _request(repo, resumed) == (end.isoformat(), "resumed")
    assert _pauses(repo) == [(NOW.isoformat(), end.isoformat())]
    _ask(repo, "resume")
    assert _apply(repo, state, end) == ["resume: not paused"]
    assert _pauses(repo) == [(NOW.isoformat(), end.isoformat())]


def test_the_pause_is_the_factorys_whichever_project_takes_the_request(repo):
    """2026-11-16 and 2026-11-18: the top bar sends Pause and Resume with the project on screen.
    The pause sat in travel-companion's state while Softfield's direction ran, and three resumes
    sent from coaster-ranker answered "not paused". The open pause event is the factory's."""
    here, elsewhere = State(), State()  # two projects' states, one metrics database
    _ask(repo, "pause")
    _apply(repo, here)
    _ask(repo, "pause")
    later = NOW + timedelta(minutes=5)
    assert _apply(repo, elsewhere, later) == ["pause: already paused, since 12:00"]
    assert elsewhere.owner_pause == NOW.isoformat()
    _ask(repo, "resume")
    end = NOW + timedelta(minutes=20)
    assert _apply(repo, State(), end) == ["resume: resumed"]  # a third project's
    assert _pauses(repo) == [(NOW.isoformat(), end.isoformat())]


def test_a_pause_outlives_the_state_files_reload(repo):
    """A restart reads state.json again: the pause is in it, so the runner stays paused."""
    path = repo / ".softfield" / "var" / "runs" / "state.json"
    state = load_state(path)
    _ask(repo, "pause")
    _apply(repo, state)
    save_state(state, path)
    assert load_state(path).owner_pause == NOW.isoformat()


def test_the_pause_and_resume_requests_are_taken_during_a_wait(repo):
    """`take_switches`: a wait applies a resume as it does a switch; the rest waits for the
    pick, which may commit."""
    state = State(owner_pause=NOW.isoformat())
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        metrics.add_request(conn, project, "queue", "m4-12", None, NOW.isoformat())
        metrics.add_request(conn, project, "resume", None, None, NOW.isoformat())
        assert switches.take_switches(conn, project, state, NOW) == ["resume: resumed"]
        assert state.owner_pause is None
        assert [r["kind"] for r in metrics.open_requests(conn, project)] == ["queue"]
    finally:
        conn.close()


def test_the_newest_pause_or_resume_of_the_projects_is_the_one_taken(repo):
    """ADR 64: whichever project's row it is on; other requests, and other projects', wait."""
    state = State()
    conn = metrics.open_db(_db(repo))
    try:
        here, there, far = (
            metrics.upsert_project(conn, name) for name in (repo.name, "elsewhere", "far")
        )
        at = NOW.isoformat()
        for project, kind in (
            (there, "pause"),
            (here, "resume"),
            (there, "pause"),
            (far, "resume"),
        ):
            metrics.add_request(conn, project, kind, None, None, at)
        metrics.add_request(conn, here, "queue", "m4-12", None, at)
        assert switches.take_pauses(conn, {here, there}, state, NOW) == [
            f"pause: {switches.SENT_SINCE}",
            f"resume: {switches.SENT_SINCE}",
            "pause: paused: nothing runs until you resume",
        ]
        assert state.owner_pause == at and metrics.open_pause(conn) == at
        assert [r["kind"] for r in metrics.open_requests(conn, here)] == ["queue"]
        assert [r["kind"] for r in metrics.open_requests(conn, far)] == ["resume"]
    finally:
        conn.close()


def test_a_wait_leaves_a_change_for_the_pick(repo):
    plant = _ask(repo, "plant", None, _idea("Blue ducks"))
    change = _ask(repo, "change", str(plant), CANCEL)
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.find_project(conn, repo.name)
        assert project is not None
        assert switches.take_switches(conn, project, State(), NOW) == []
    finally:
        conn.close()
    assert _request(repo, change) == (None, None) and _request(repo, plant) == (None, None)
