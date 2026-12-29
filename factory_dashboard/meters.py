"""Claude's and Copilot's meters, as the pages call them: each window's reading, its forecast,
its pace, the reserve's levers and the room to spare. The Overview, the planning page and the
History draw them; this module imports none of those.
"""

import sqlite3
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from factory_dashboard import queries
from runner import allowance, dispatch, metrics, session, waits
from runner.requests import RESERVE
from runner.state import State, load_state

if TYPE_CHECKING:
    from runner.config import Config

# [claude] in the machine's factory.toml: reserve for the lead starts at 70% of the week.
WEEK_MARK = 0.70
# [claude] in the machine's factory.toml: reserve for you starts at 75% of the 5-hour window.
FIVE_HOUR_MARK = 0.75
MARK_LABEL = "lead tickets go last from here"  # what either mark means
FIVE_HOUR = timedelta(hours=5)
WEEK = timedelta(days=7)


# --- the allowance ---------------------------------------------


@dataclass(frozen=True)
class WindowAllowance:
    """One window's allowance for one agent group."""

    label: str  # e.g. "Claude", "Copilot"
    window: str  # e.g. "five_hour", "seven_day", "month"
    display: str  # e.g. "5-hour window", "week", "month"
    value: float | None  # 0..1 from reading, or None
    resets_at: str | None  # ISO time
    percent: str | None  # e.g. "80%"
    mark: float | None  # threshold mark (0..1) or None
    mark_label: str | None  # explanation of the mark
    reset_label: str | None  # e.g. "resets at 17:00" or "resets on Oct 9"
    read_label: str | None  # e.g. "read at 03:59" or "read on Oct 26 22:10"
    status: str | None  # e.g. "reset since, no new reading" or "no data yet"
    read_at: str | None = None  # ISO time of the reading (the row's `at`)
    rate: str | None = None  # F61 D1: "at this rate: out Thu 13:38, 3 days 3 h before the reset"
    rate_out: bool = False  # the window runs out before its reset: the warn ink
    ahead: float | None = None  # F61 D4: projected use at the reset (0..1), the ghost's end


WINDOW_LENGTH = {"five_hour": FIVE_HOUR, "seven_day": WEEK, "month": allowance.MONTH}
NO_DATA = "no data yet"
RESET_SINCE = "reset since, no new reading"


def _at_or_on(at: datetime, now: datetime) -> str:
    """A time in a meter's words: "at 17:00" today, "on Oct 9 12:00" on another day."""
    if at.date() == now.astimezone().date():
        return f"at {at:%H:%M}"
    return f"on {at:%b} {at.day} {at:%H:%M}"


def _reset_label(resets: datetime, now: datetime) -> str:
    return f"resets {_at_or_on(resets, now)}"


def forecast(
    value: float, read_at: datetime, resets_at: datetime, length: timedelta, now: datetime
) -> tuple[datetime | None, float] | None:
    """F61 D2, D3: when the window runs out at this rate, and its use at the reset.

    The rate is the reading over the time from the window's start (``resets_at`` minus
    ``length``) to the reading. Returns ``(out_time, use_at_reset)``, ``out_time`` none when
    the window lasts to its reset and ``use_at_reset`` capped at 1; or none when less than 10%
    of the window had passed at the reading, or the reading is 0. ``now`` isn't used: the
    reading's own time is.
    """
    elapsed = (read_at - (resets_at - length)).total_seconds()
    if elapsed < length.total_seconds() * 0.1 or value <= 0:
        return None
    rate = value / elapsed
    out_time = read_at + timedelta(seconds=max(1.0 - value, 0.0) / rate)
    use_at_reset = min(value + rate * (resets_at - read_at).total_seconds(), 1.0)
    return (out_time if out_time < resets_at else None, use_at_reset)


def _gap(span: timedelta) -> str:
    """F61 D1: "3 days 3 h", "1 day", "5 h", or "40 min" under an hour."""
    if span < timedelta(minutes=59, seconds=30):
        return f"{max(round(span.total_seconds() / 60), 1)} min"
    days, hours = divmod(round(span.total_seconds() / 3600), 24)
    words = [f"{days} day{'s' if days != 1 else ''}"] if days else []
    return " ".join(words + ([f"{hours} h"] if hours else []))


def _rate_line(
    value: float, read_at: datetime, resets: datetime, length: timedelta, now: datetime
) -> tuple[str, bool, float] | None:
    """F61 D1: one meter's "at this rate" words, whether it runs out before the reset,
    and the ghost's end; none when it is too early to tell."""
    projected = forecast(value, read_at, resets, length, now)
    if projected is None:
        return None
    out, use_at_reset = projected
    if out is None:
        return (
            f"at this rate: lasts to the reset, about {use_at_reset:.0%} by then",
            False,
            use_at_reset,
        )
    if out <= now:
        return "at this rate: out any time now", True, use_at_reset
    when = f"{out:%H:%M}" if out - now < timedelta(hours=24) else f"{out:%a %H:%M}"
    return f"at this rate: out {when}, {_gap(resets - out)} before the reset", True, use_at_reset


def _ran_unread(conn: sqlite3.Connection, read_at: str | None) -> str | None:
    """Copilot's words when its runs finished with no reading since ``read_at`` (none: ever).

    With a reading, count jobs started after it that have ended; with no reading,
    only jobs that have ended. By their start: the job that made a reading records it just
    before its own end. A job still running hasn't been read yet, which is no failure."""
    if read_at:
        count = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE agent LIKE 'copilot-%' "
            "AND started > ? AND ended IS NOT NULL",
            (read_at,),
        ).fetchone()[0]
    else:
        count = conn.execute(
            "SELECT COUNT(*) FROM jobs WHERE agent LIKE 'copilot-%' AND ended IS NOT NULL",
        ).fetchone()[0]
    if not count:
        return None
    times = "time" if count == 1 else "times"
    return f"Copilot ran {count} {times} since, but its usage couldn't be read"


def _agent_allowances(
    conn: sqlite3.Connection,
    agent_prefix: str,
    agent_label: str,
    windows: list[tuple[str, str, float | None, str | None]],
    now: datetime,
) -> list[WindowAllowance]:
    """One agent group's rows (Claude, Copilot), from its latest reading per window.

    ``windows`` is a list of (window_key, display_label, mark_or_None, mark_label_or_None).
    """
    readings = metrics.latest_readings(conn, agent_prefix)
    rows: list[WindowAllowance] = []
    for wkey, wdisplay, mark, mlabel in windows:
        row = readings.get(wkey)
        value = None if row is None else row["value"]
        resets_at = None if row is None else row["resets_at"]
        at = None if row is None else row["at"]
        resets = queries.local(resets_at) if resets_at else None
        read_at = queries.local(at) if at else None
        if value is None:
            status: str | None = NO_DATA
        elif resets is not None and resets <= now:
            status, value = RESET_SINCE, None  # the reading is stale: no percentage
        else:
            status = None
        if agent_label == "Copilot":
            status = _ran_unread(conn, at) or status
        # F61 D3, F314 D2: only on a fresh reading, with nothing run unread since
        rate = None
        if status is None and value and read_at and resets:
            rate = _rate_line(value, read_at, resets, WINDOW_LENGTH[wkey], now)
        rows.append(
            WindowAllowance(
                label=agent_label,
                window=wkey,
                display=wdisplay,
                value=value,
                resets_at=resets_at,
                percent=None if value is None else f"{value:.0%}",
                mark=mark,
                mark_label=mlabel,
                reset_label=_reset_label(resets, now) if resets and status is None else None,
                read_label=f"read {_at_or_on(read_at, now)}" if read_at else None,
                status=status,
                read_at=at,
                rate=rate[0] if rate else None,
                rate_out=bool(rate and rate[1]),
                ahead=rate[2] if rate else None,
            )
        )
    return rows


def agent_allowances(conn: sqlite3.Connection, now: datetime) -> list[WindowAllowance]:
    """Every agent group's allowance, one row per window."""
    claude = _agent_allowances(
        conn,
        queries.LEAD_PREFIX,
        "Claude",
        [
            ("five_hour", "5-hour window", FIVE_HOUR_MARK, MARK_LABEL),
            ("seven_day", "week", WEEK_MARK, MARK_LABEL),
        ],
        now,
    )
    copilot = _agent_allowances(
        conn,
        "copilot-",
        "Copilot",
        [
            ("month", "month", None, None),
        ],
        now,
    )
    return claude + copilot


# Claude's windows each have the owner's reserve switch (f8 D4): allowance window -> switch
SWITCH_OF = {"five_hour": session.FIVE_HOUR, "seven_day": session.WEEK}


@dataclass
class Switch:
    """One reserve switch beside its Claude meter."""

    name: str  # "week" or "five_hour": the reserve request's subject
    label: str  # the runner's words for it (`session.SWITCHES`)
    until: str | None  # "Mon 21:40" while it is on, as `set_switch` words it; None when off
    asked: str | None  # "on" or "off": the owner's latest request the runner hasn't taken


def _runner_state(conn: sqlite3.Connection, project: str) -> tuple["Config | None", State | None]:
    """The project's config and the runner's state.json (in the config's ``runs_dir``, found as
    ``queries._config`` finds the config): None for each that can't be read."""
    config = queries._config(conn, project)
    try:
        state = load_state(config.runs_dir / "state.json") if config else None
    except (OSError, ValueError):  # unreadable: shown off, as the runner's own would be lost
        state = None
    return config, state


def reserve_switches(conn: sqlite3.Connection, project: str, now: datetime) -> dict[str, Switch]:
    """Each Claude window's switch, by allowance window, from the runner's state.json: no config
    or no file and both are off. A switch asked for shows at once (owner, 2026-10-07)."""
    _, state = _runner_state(conn, project)
    asked = {
        row["subject"]: row["value"]
        for row in conn.execute(
            "SELECT r.subject, r.value FROM owner_requests r"
            " JOIN projects p ON p.id = r.project_id"
            " WHERE p.name = ? AND r.done IS NULL AND r.kind = ? ORDER BY r.id",
            (project, RESERVE),
        )
    }
    switches = {}
    for window, name in SWITCH_OF.items():
        until = None
        if state is not None and session.switch_on(state, name, now):
            ends = queries.local(state.switches[name])
            until = f"{ends + timedelta(hours=session.USE_RESERVE_HOURS):%a %H:%M}"
        switches[window] = Switch(name, session.SWITCHES[name], until, asked.get(name))
    return switches


@dataclass(frozen=True)
class WeekPace:
    """What the week meter says about the pace that holds lead tickets back (F9, f9-29)."""

    state: str  # "on" pace, "over" it, or "last" hours (the last 10% of the week)
    post: float | None  # today's pace line, 0..1: the post; None in the last hours
    used: float  # 0..1: the stretch past ``post`` is hazard-striped
    pace: str  # "33%"
    until: str | None  # "Sun 8 Nov 04:00": when lead tickets go on again, or the reset
    full: bool = False  # in the last hours with the week all used
    limit: bool = False  # at Claude's real limit (100% or a rest)


def _day_time(at: datetime) -> str:
    at = at.astimezone()
    return f"{at:%a} {at.day} {at:%b %H:%M}"


def window_pace(window: allowance.Window, at: datetime, cost: float = 0.0) -> WeekPace | None:
    """The pace of one fixed window at ``at``, for a job of expected cost ``cost``: the state,
    the post, what is used and the pace's words. No post in its last 10%; None for a rolling
    window or one with no reset. The caller says when it lifts (``until``). The Overview reads it
    for now, the History for each pick."""
    used = window.used / (window.capacity or 1.0)
    full = used >= 1.0 - allowance.EPS
    if allowance.in_sweep(window, at):
        return WeekPace("last", None, used, "", None, full=full)
    line = allowance.pace_line(window, at)
    if line is None:
        return None
    share = line / (window.capacity or 1.0)
    held = allowance.lead_hold(window.name, [window], cost, at) is not None
    room_val = allowance.room(window, at)
    if room_val is not None and room_val >= allowance.ROOM - allowance.EPS and not held:
        state = "under"
    else:
        state = "over" if held else "on"
    return WeekPace(state, min(share, 1.0), used, f"{share:.0%}", None)


def claude_pace(conn: sqlite3.Connection, project: str, now: datetime) -> WeekPace | None:
    """Claude's week pace as the runner decides it: the week from the latest readings and
    refusals with its reserve (the config's, else the mark above), the owner's lever from
    state.json, and ``allowance.lead_hold``, ``pace_line`` and ``lead_goes_at`` for every
    answer, so the page can't disagree with the pick. None at rest; with the lever on, only
    under the pace is answered, as over it and in the last hours it holds nothing (f437 D6)."""
    config, state = _runner_state(conn, project)
    lever = state is not None and session.switch_on(state, session.WEEK, now)
    readings = metrics.latest_readings(conn, queries.LEAD_PREFIX)
    week = next((w for w in waits._windows_from(readings, now) if w.name == "seven_day"), None)
    if week is None:
        return None
    reserve = config.claude_reserve if config else 1 - WEEK_MARK
    refusals = metrics.refusals(conn, queries.LEAD_PREFIX)
    week = waits._rested(replace(week, reserve=reserve), refusals, now)
    if allowance.resting(week, now):
        return None
    pace = window_pace(week, now, waits.LEAD_COST)
    if pace is None or (lever and pace.state not in ("on", "under")):
        return None
    if pace.state == "last":
        ends = week.resets_at
        return replace(pace, until=_day_time(ends) if ends else None)
    goes = allowance.lead_goes_at(week, waits.LEAD_COST, now) if pace.state == "over" else None
    at_limit = week.used >= week.capacity - allowance.EPS if week.capacity else False
    return replace(pace, until=_day_time(goes) if goes else None, limit=at_limit)


def claude_room(conn: sqlite3.Connection, project: str, now: datetime) -> waits.Room | None:
    """The room to spare in Claude's week as the runner answers it (ADR 66): the "Room to
    spare" plate. A value of its own beside ``claude_pace``, which says nothing of the last hours
    with the week's lever on. The queued jobs count, as for the runner: one parked for Claude's
    limit or its login leaves no room. None without the project's config."""
    config, state = _runner_state(conn, project)
    project_id = metrics.find_project(conn, project)
    if config is None or project_id is None:
        return None
    readings = metrics.latest_readings(conn, queries.LEAD_PREFIX)
    refusals = metrics.refusals(conn, queries.LEAD_PREFIX)
    claude = waits._claude_windows_from(config, readings, refusals, now)
    queued = [dispatch.Queued.from_row(row) for row in metrics.open_jobs(conn, project_id)]
    windows = waits._pick_windows(state or State(), claude, queued, now)
    return waits.claude_room(config, windows, now)


def copilot_pace(conn: sqlite3.Connection, now: datetime) -> WeekPace | None:
    """Copilot's month pace as the runner decides it: the windows from the latest readings
    and refusals with their rests, the pace line, and ``allowance.answer`` / ``lead_goes_at``
    for every answer, so the page can't disagree with the pick."""
    readings = metrics.latest_readings(conn, "copilot-")
    refusals = metrics.refusals(conn, "copilot-")
    windows = [waits._rested(w, refusals, now) for w in waits._windows_from(readings, now)]
    month = next((w for w in windows if w.name == "month"), None)
    if month is None or allowance.resting(month, now):
        return None
    # A job of no cost against the pace line, no reserve: the question a pre-review asks
    # (`router.stand_in(paced=True)`)
    pace = window_pace(month, now)
    if pace is None:
        return None
    if pace.state == "last":
        ends = month.resets_at
        return replace(pace, until=_day_time(ends) if ends else None)
    goes = allowance.lead_goes_at(month, 0.0, now) if pace.state == "over" else None
    return replace(pace, until=_day_time(goes) if goes else None)
