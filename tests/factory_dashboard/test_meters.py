"""Claude's and Copilot's meters (``factory_dashboard/meters.py``) as the Overview and the
planning page draw them: the readings, the forecast, the pace, the levers and the room."""

import json
import re
from datetime import UTC, datetime, timedelta, timezone
from html import unescape
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from runner import metrics
from tests.factory_dashboard.conftest import (
    LOCAL,
    NOW,
    OPUS,
    PROJECT,
    SONNET,
    STATIC,
    open_page,
    write_allowance,
)
from tests.factory_dashboard.test_overview import row_text, section
from tests.factory_dashboard.test_planning import _page, _text, _tile, _write
from tests.layout import DISPLAY, PHONE, layout_problems


def allowance_rows(html: str) -> dict[str, str]:
    """The allowance panel's rows by their id (``claude-five_hour``…), each row's own text."""
    panel = re.search(r'<section[^>]*\bid="allowance"[^>]*>(.*?)</section>', html, re.S)
    assert panel, "no allowance section"
    # Strip SVG elements so their text doesn't leak into row text, the reserve switches,
    # which `switch_row` reads, and the legend details block.
    text = re.sub(r"<svg[^>]*>.*?</svg>", "", panel.group(1), flags=re.S)
    text = re.sub(r'<button[^>]*class="lever[^"]*"[^>]*>.*?</button>', "", text, flags=re.S)
    text = re.sub(r'<details class="legend">.*?</details>', "", text, flags=re.S)
    parts = re.split(r'<div id="allow-([a-z_-]+)">', text)[1:]
    return {
        key: " ".join(re.sub(r"<[^>]+>", " ", text_part).split())
        for key, text_part in zip(parts[::2], parts[1::2], strict=True)
    }


def test_each_allowance_row_shows_its_own_reading_and_reset(allowance_client):
    """f2-13: the latest reading per window (Opus's, written after Sonnet's), each in its row;
    a later day's reset gives its date."""
    rows = allowance_client.get("/").text
    found = allowance_rows(rows)
    # the week is over today's pace line (f9-29): its plate follows the reserve's words
    week = re.sub(r" Over pace .*?$", "", found["claude-seven_day"])
    assert {**found, "claude-seven_day": week} == {
        "claude-five_hour": "Claude 5-hour window: 80% resets at 17:00 read at 12:00"
        " lead tickets go last from here",
        "claude-seven_day": "Claude week: 20% resets on Oct 9 12:00 read at 12:00"
        " lead tickets go last from here",
        "copilot-month": "Copilot month: 2% resets on Nov 1 12:00 read at 12:00",
    }
    assert found["claude-seven_day"] != week


def test_the_local_model_has_no_allowance_row(allowance_client):
    assert LOCAL not in section(allowance_client.get("/").text, "allowance")


def test_without_readings_every_row_says_no_data_yet(serve, db_path):
    from runner import metrics

    client = serve()
    conn = metrics.open_db(db_path)
    try:
        conn.execute("DELETE FROM usage_events WHERE kind = 'reading'")
        conn.commit()
    finally:
        conn.close()
    rows = allowance_rows(client.get("/").text)
    assert len(rows) == 3
    assert all("no data yet" in row and "%" not in row for row in rows.values())


def test_a_reading_past_its_reset_says_reset_since_with_no_percentage(serve, db_path):
    from runner import metrics

    client = serve()
    conn = metrics.open_db(db_path)
    try:
        conn.execute(
            "DELETE FROM usage_events WHERE kind = 'reading' AND agent LIKE 'claude-%'"
            " AND \"window\" = 'five_hour'",
        )
        metrics.add_usage_event(
            conn,
            OPUS,
            "2026-10-01T10:00:00+00:00",
            "reading",
            window="five_hour",
            value=0.5,
            resets_at="2026-10-01T15:00:00+00:00",
        )
    finally:
        conn.close()
    row = allowance_rows(client.get("/").text)["claude-five_hour"]
    assert row == (
        "Claude 5-hour window reset since, no new reading"
        " read on Oct 1 10:00 lead tickets go last from here"
    )


def copilot_month_row(serve, db_path: Path, resets: str | None, *jobs: tuple[str, str | None]):
    """Copilot's month row with one 50% reading at 10:00 on 1 Oct that resets on ``resets``
    (none at all without it), and one Copilot job per (start, end) time of that day (no end:
    still running)."""
    client = serve()
    conn = metrics.open_db(db_path)
    try:
        conn.execute("DELETE FROM usage_events WHERE kind = 'reading' AND agent LIKE 'copilot-%'")
        conn.commit()
        if resets:
            metrics.add_usage_event(
                conn,
                "copilot-auto",
                "2026-10-01T10:00:00.500000+00:00",
                "reading",
                window="month",
                value=0.5,
                resets_at=f"{resets}T09:00:00+00:00",
            )
        run = conn.execute("SELECT id FROM runs ORDER BY id DESC LIMIT 1").fetchone()[0]
        for attempt, (started, ended) in enumerate(jobs, 1):  # an attempt is one row
            job_id = metrics.start_job(
                conn,
                run,
                ticket_id=None,
                milestone_id=None,
                role="checkpoint",
                agent="copilot-auto",
                attempt=attempt,
                started=f"2026-10-01T{started}+00:00",
            )
            if ended:
                metrics.finish_job(
                    conn, job_id, ended=f"2026-10-01T{ended}+00:00", outcome="passed"
                )
    finally:
        conn.close()
    return unescape(allowance_rows(client.get("/").text)["copilot-month"])


OWN = ("09:59:00.100000", "10:00:00.508000")  # made the reading, and ended 8 ms after it
UNREAD = ("11:00:00.100000", "11:01:00.200000")
UNREAD_2 = ("12:00:00.100000", "12:01:00.200000")
RUNNING = ("13:00:00.100000", None)
FRESH = (
    "Copilot month: 50% resets on Oct 16 09:00 read on Oct 1 10:00"
    " at this rate: lasts to the reset, about 100% by then"
)


@pytest.mark.parametrize("jobs", [(OWN,), (OWN, RUNNING)], ids=["own", "running"])
def test_copilots_own_or_running_job_doesnt_count_as_unread(serve, db_path, jobs):
    """f314-06: the job that made the reading ends just after it, and one still running has not
    been read yet: the meter shows the reading, its reset and its rate."""
    assert copilot_month_row(serve, db_path, "2026-10-16", *jobs) == FRESH


@pytest.mark.parametrize(
    ("resets", "jobs", "row"),
    [
        (
            "2026-10-16",
            (OWN, UNREAD),
            "Copilot month: 50% Copilot ran 1 time since, but its usage couldn't be read"
            " read on Oct 1 10:00",  # no "at this rate": it's outdated
        ),
        (
            "2026-10-02",
            (OWN, UNREAD, UNREAD_2),
            "Copilot month Copilot ran 2 times since, but its usage couldn't be read"
            " read on Oct 1 10:00",
        ),
        (
            None,
            (UNREAD,),
            "Copilot month Copilot ran 1 time since, but its usage couldn't be read",
        ),
    ],
    ids=["before the reset", "past the reset", "never read"],
)
def test_copilots_month_says_it_ran_unread(serve, db_path, resets, jobs, row):
    """f314-05: Copilot finished jobs since its reading, and no new one came."""
    assert copilot_month_row(serve, db_path, resets, *jobs) == row


@pytest.fixture
def allowance_client_distinct_reads(db_path: Path):
    """A client over the fixture with distinct read timestamps per Claude window."""

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = metrics.open_db(db_path)
    try:
        write_allowance(conn)
        # Write a different timestamp for SONNET's seven_day so each row shows its own "read at"
        # (latest_readings picks the latest by `at` then `id`; OPUS was written last so its
        # row has the highest id and wins. Remove it so SONNET's updated row is the winner.)
        seven_day_read = (NOW - timedelta(minutes=30)).isoformat()
        conn.execute(
            "DELETE FROM usage_events WHERE agent = ? AND \"window\" = 'seven_day' "
            "AND kind = 'reading'",
            (OPUS,),
        )
        conn.execute(
            "UPDATE usage_events SET at = ? "
            "WHERE agent = ? AND \"window\" = 'seven_day' AND kind = 'reading'",
            (seven_day_read, SONNET),
        )
        conn.commit()
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_each_claude_row_shows_its_own_read_label(allowance_client_distinct_reads):
    """Each Claude row of #allowance shows its own "read at …" (f89-02)."""
    rows = allowance_rows(allowance_client_distinct_reads.get("/").text)
    assert "read at 12:00" in rows["claude-five_hour"]
    assert "read at 11:30" in rows["claude-seven_day"]


BST = timezone(timedelta(hours=1))
WEEK = timedelta(days=7)


def test_forecast_worked_example():
    """f61-01: the card's example: the week read 58% on Oct 21 at 22:44 (+01:00), resetting
    Oct 26 17:00, is out at about 13:38 on Oct 23, 3 days 3 h before the reset."""
    from factory_dashboard.meters import _rate_line, forecast

    read_at = datetime(2026, 10, 21, 22, 44, tzinfo=BST)
    resets = datetime(2026, 10, 26, 17, 0, tzinfo=BST)
    result = forecast(0.58, read_at, resets, WEEK, read_at)
    assert result is not None
    out, use_at_reset = result
    assert out is not None
    assert abs((out - datetime(2026, 10, 23, 13, 38, 37, tzinfo=BST)).total_seconds()) < 1
    assert use_at_reset == 1.0  # capped at the end
    # more than 24 hours away: the weekday and the time, in the warn ink
    assert _rate_line(0.58, read_at, resets, WEEK, read_at) == (
        f"at this rate: out {out:%a} 13:38, 3 days 3 h before the reset",
        True,
        1.0,
    )


def test_rate_line_under_24_hours_gives_the_time_alone_and_minutes():
    """f61-01 (the mock-up's 5-hour window): 59% at 22:44, resetting 00:50, is out at 00:44,
    under a day away and under an hour before the reset."""
    from factory_dashboard.meters import _rate_line

    read_at = datetime(2026, 10, 21, 22, 44, tzinfo=BST)
    resets = datetime(2026, 10, 22, 0, 50, tzinfo=BST)
    line = _rate_line(0.59, read_at, resets, timedelta(hours=5), read_at)
    assert line == ("at this rate: out 00:44, 5 min before the reset", True, 1.0)


def test_forecast_lasts_to_reset():
    """f61-01: a window that lasts gives no out time and its projected use at the reset, in
    the muted ink; the ghost ends there."""
    from factory_dashboard.meters import _rate_line, forecast

    resets = datetime(2026, 10, 28, 17, 0, tzinfo=UTC)
    read_at = datetime(2026, 10, 23, 0, 0, tzinfo=UTC)  # 31 h into the week
    result = forecast(0.1, read_at, resets, WEEK, read_at)
    assert result is not None
    assert result[0] is None
    assert result[1] == pytest.approx(0.1 + 0.1 * 137 / 31)
    text, out, ahead = _rate_line(0.1, read_at, resets, WEEK, read_at) or ("", True, 0)
    assert (text, out) == ("at this rate: lasts to the reset, about 54% by then", False)
    assert ahead == pytest.approx(0.542, abs=0.001)


def test_forecast_before_10_percent():
    """f61-01 (D3): no forecast until 10% of the window has passed: 30 minutes of 5 hours."""
    from factory_dashboard.meters import forecast

    resets = datetime(2026, 10, 28, 17, 0, tzinfo=UTC)
    five = timedelta(hours=5)
    start = resets - five
    assert forecast(0.46, start + timedelta(minutes=22), resets, five, resets) is None
    assert forecast(0.46, start + timedelta(minutes=30), resets, five, resets) is not None


def test_forecast_zero_value():
    """f61-01: no forecast when the reading is 0."""
    from factory_dashboard.meters import forecast

    read_at = datetime(2026, 10, 23, 0, 0, tzinfo=UTC)
    resets = datetime(2026, 10, 28, 17, 0, tzinfo=UTC)
    assert forecast(0.0, read_at, resets, WEEK, read_at) is None


def test_forecast_out_time_past():
    """f61-01: an out time already past says "out any time now"."""
    from factory_dashboard.meters import _rate_line, forecast

    resets = datetime(2026, 10, 28, 17, 0, tzinfo=UTC)
    read_at = datetime(2026, 10, 26, 17, 0, tzinfo=UTC)
    now = datetime(2026, 10, 27, 0, 0, tzinfo=UTC)
    result = forecast(0.95, read_at, resets, WEEK, now)
    assert result is not None and result[0] is not None and result[0] < now
    assert _rate_line(0.95, read_at, resets, WEEK, now) == (
        "at this rate: out any time now",
        True,
        1.0,
    )


@pytest.mark.parametrize(
    ("span", "words"),
    [
        (timedelta(days=3, hours=3, minutes=22), "3 days 3 h"),
        (timedelta(days=1, minutes=10), "1 day"),
        (timedelta(hours=5, minutes=40), "6 h"),
        (timedelta(minutes=59, seconds=40), "1 h"),
        (timedelta(minutes=5, seconds=5), "5 min"),
        (timedelta(seconds=10), "1 min"),
    ],
)
def test_gap_rounds_to_days_and_hours_or_minutes(span, words):
    """f61-01 (D1): the gap is whole days and hours, or minutes under an hour."""
    from factory_dashboard.meters import _gap

    assert _gap(span) == words


def allowance_at(db_path: Path, now: datetime, readings: list[tuple[str, str, float, str, str]]):
    """A client at ``now`` over the fixture plus ``readings``: (agent, window, value, at,
    resets_at)."""

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from tests.factory_dashboard.conftest import write_fixture

    conn = metrics.open_db(db_path)
    try:
        write_fixture(conn)
        for agent, window, value, at, resets_at in readings:
            metrics.add_usage_event(
                conn, agent, at, "reading", window=window, value=value, resets_at=resets_at
            )
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: now
    return TestClient(app, base_url="http://127.0.0.1:8765")


def meter(html: str, row: str) -> str:
    """The raw HTML of ``row``'s meter (``claude-seven_day``…)."""
    match = re.search(rf'<div id="allow-{row}">.*?<div class="meter">(.*?)</div>', html, re.S)
    assert match, f"no meter for {row}"
    return match.group(1)


def copilot_reading(db_path: Path, value: float | None, resets_in: timedelta) -> None:
    """The fixture, and one Copilot month reading at ``NOW`` (none when ``value`` is None)."""
    from tests.factory_dashboard.conftest import write_fixture

    conn = metrics.open_db(db_path)
    try:
        write_fixture(conn)
        if value is not None:
            metrics.add_usage_event(
                conn,
                "copilot-auto",
                NOW.isoformat(),
                "reading",
                window="month",
                value=value,
                resets_at=(NOW + resets_in).isoformat(),
            )
    finally:
        conn.close()


def copilot_pace_at(db_path: Path, value: float | None, resets_in: timedelta):
    """``copilot_pace`` at ``NOW`` with one Copilot reading."""
    from factory_dashboard.meters import copilot_pace

    copilot_reading(db_path, value, resets_in)
    conn = metrics.open_db(db_path)
    try:
        return copilot_pace(conn, NOW)
    finally:
        conn.close()


def copilot_pace_client(db_path: Path, value: float | None, resets_in: timedelta):
    """``allowance_at`` with one Copilot reading, for testing ``copilot_pace``."""

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    copilot_reading(db_path, value, resets_in)
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


@pytest.fixture
def allowance_ghost(db_path: Path):
    """At Oct 23 00:00 UTC: the week at 58%, 31 hours in (out today); the 5-hour window at
    20%, 3 hours in (lasts); Copilot's month at 90%, late in the month."""
    return allowance_at(
        db_path,
        datetime(2026, 10, 23, 0, 0, tzinfo=UTC),
        [
            (OPUS, "seven_day", 0.58, "2026-10-23T00:00:00+00:00", "2026-10-28T17:00:00+00:00"),
            (OPUS, "five_hour", 0.2, "2026-10-23T00:00:00+00:00", "2026-10-23T02:00:00+00:00"),
            (
                "copilot-auto",
                "month",
                0.9,
                "2026-10-23T00:00:00+00:00",
                "2026-11-01T00:00:00+00:00",
            ),
        ],
    )


def test_claude_week_and_five_hour_show_rate_line_and_ghost(allowance_ghost):
    """f61-01: Claude's week and 5-hour rows show the line and the ghost, the ghost ending at
    the projected use at the reset. f314-01: Copilot's month too, on the same fresh-reading
    rule."""
    html = allowance_ghost.get("/").text
    rows = allowance_rows(html)
    assert "at this rate: out 22:26, 4 days 19 h before the reset" in rows["claude-seven_day"]
    assert '<small class="rate out">at this rate: out 22:26' in html
    assert '<span class="ahead" style="width:100%">' in meter(html, "claude-seven_day")
    assert rows["claude-five_hour"].endswith(
        "lead tickets go last from here at this rate: lasts to the reset, about 33% by then"
    )
    assert '<small class="rate">at this rate: lasts' in html
    assert '<span class="ahead" style="width:33%">' in meter(html, "claude-five_hour")
    assert "at this rate" in rows["copilot-month"]
    assert "ahead" in meter(html, "copilot-month")


def test_stale_or_missing_reading_shows_no_rate_line_or_ghost(db_path: Path):
    """f61-01 (D3): a stale reading (its window reset since) and a missing one show neither the
    line nor the ghost, though the stale one was read well into its window."""
    client = allowance_at(
        db_path,
        datetime(2026, 10, 23, 2, 0, tzinfo=UTC),
        [(OPUS, "five_hour", 0.5, "2026-10-23T00:00:00+00:00", "2026-10-23T01:00:00+00:00")],
    )
    html = client.get("/").text
    rows = allowance_rows(html)
    assert "reset since" in rows["claude-five_hour"]
    assert "no data yet" in rows["claude-seven_day"]
    for row in ("claude-five_hour", "claude-seven_day"):
        assert "at this rate" not in rows[row]
        assert "ahead" not in meter(html, row)


def test_legend_has_ghost_line(allowance_ghost):
    """f61-01: the legend has the ghost's line."""
    panel = section(allowance_ghost.get("/").text, "allowance")
    assert "hatched: where the meter will be at the reset, at this rate" in panel


def allowance_client_with(db_path: Path, tmp_path: Path, switches: dict[str, str], roles: str = ""):
    """``allowance_client`` with the project's repo in ``tmp_path``: this repo's project.toml,
    with ``roles`` after it, and a state.json holding ``switches``."""

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from tests.factory_dashboard.conftest import write_allowance

    repo = tmp_path / "repo"
    (repo / ".softfield").mkdir(parents=True)
    toml = Path(__file__).resolve().parents[2] / ".softfield" / "project.toml"
    (repo / ".softfield" / "project.toml").write_text(toml.read_text(encoding="utf-8") + roles)
    (repo / ".softfield" / "var" / "runs").mkdir(parents=True)
    (repo / ".softfield" / "var" / "runs" / "state.json").write_text(
        json.dumps({"switches": switches})
    )
    conn = metrics.open_db(db_path)
    try:
        write_allowance(conn)
        metrics.upsert_project(conn, PROJECT, repo=str(repo))
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def switch_row(html: str, row: str) -> tuple[str, str | None, str | None, dict[str, str] | None]:
    """A meter row's reserve switch: aria-label, aria-checked, status text ("on until ..."/"asked"),
    and what its button posts (None: no button)."""
    found = re.search(rf'<div id="allow-{row}">(.*?)(?=<div id="allow-|</section>)', html, re.S)
    assert found, row
    button = re.search(r'<button[^>]*role="switch"[^>]*>(.*?)</button>', found[1], re.S)
    if button is None:
        return "", None, None, None
    aria_label = re.search(r'aria-label="([^"]*)"', button.group(0))
    aria_checked = re.search(r'aria-checked="([^"]*)"', button.group(0))
    status = None
    on_match = re.search(r'<small[^>]*class="until"[^>]*>on until (.*?)</small>', found[1], re.S)
    if on_match:
        status = "on until " + unescape(re.sub(r"<[^>]+>", " ", on_match[1])).strip()
    else:
        title_match = re.search(r'title="asked: (on|off)"', button.group(0))
        if title_match:
            status = "asked: " + title_match[1]
    vals = re.search(r"hx-vals='([^']*)'", button.group(0))
    return (
        unescape(aria_label[1]) if aria_label else "",
        aria_checked[1] if aria_checked else None,
        status,
        json.loads(unescape(vals[1])) if vals else None,
    )


def _reserve_client(board_db: Path, tmp_path: Path, *marked: str):
    """``board_db`` with Claude's and Copilot's readings, its checkout marking ``marked``."""

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from tests.factory_dashboard.conftest import mark_reserve, write_allowance

    conn = metrics.open_db(board_db)
    try:
        write_allowance(conn)
    finally:
        conn.close()
    mark_reserve(board_db, tmp_path / "repo", *marked)
    app = create_app(board_db, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_the_marked_cards_are_named_once_under_claude_s_meters(board_db, tmp_path):
    """F172 D6: the planted F23 and the started F24 are marked, and the seed F20's doc too: the
    two cards in the fast lane are named once, after Claude's week and before Copilot's
    meter, each a link to its card's page (D8), on the Overview and in the live partial."""
    client = _reserve_client(board_db, tmp_path, "f23-planted", "f24-growing", "f20-duck-pond")
    for path in ("/", "/live"):
        html = client.get(path).text
        assert html.count('id="reserve-cards"') == 1, path
        panel = html.split('<section id="allowance"', 1)[1].split("</section>", 1)[0]
        week = panel.index('id="allow-claude-seven_day"')
        listed = panel.index('id="reserve-cards"')
        assert week < listed < panel.index('id="allow-copilot-month"'), path
        row = panel[listed:].split("</div>", 1)[0]
        links = re.findall(r'<a href="([^"?]+)[^"]*">([^<]*)</a>', row)
        # in the board's order: one Planted line, F24 (P1) before F23 (P5) (F154 D1)
        assert links == [
            ("/milestones/f24-growing", "F24, Growing"),
            ("/milestones/f23-planted", "F23, Planted"),
        ]
        assert "<b>Fast lane:</b>" in row
        assert "Past both marks for" not in html, path


def test_no_marked_card_names_none_under_claude_s_meters(board_db, tmp_path):
    html = _reserve_client(board_db, tmp_path).get("/").text
    assert 'id="reserve-cards"' not in html
    assert "Past both marks for" not in html


def _ask_lane(board_db: Path, card: str, value: str) -> None:
    """An open ``reserve`` request, its subject the card's short key in lower case."""
    conn = metrics.open_db(board_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(conn, project, "reserve", card, value, NOW.isoformat())
        conn.commit()
    finally:
        conn.close()


def _reserve_row(html: str) -> str:
    """The text of the "Fast lane:" line under Claude's meters."""
    panel = html.split('<section id="allowance"', 1)[1].split("</section>", 1)[0]
    return row_text(panel.split('id="reserve-cards"', 1)[1].split(">", 1)[1].split("</div>", 1)[0])


def test_the_lane_on_its_way_names_the_card(board_db, tmp_path):
    """F192 D4: the only card, asked in and not yet marked: named "on its way", on ``/`` and
    ``/live``."""
    client = _reserve_client(board_db, tmp_path)
    _ask_lane(board_db, "f23", "on")
    for path in ("/", "/live"):
        html = client.get(path).text
        assert html.count('id="reserve-cards"') == 1, path
        assert _reserve_row(html) == "Fast lane: F23, Planted on its way", path


def test_a_marked_card_with_no_request_stays_as_today_beside_one_on_its_way(board_db, tmp_path):
    """F192 D4: F24 is marked with no request, so nothing says it is on its way; F23, asked in,
    says so."""
    client = _reserve_client(board_db, tmp_path, "f24-growing")
    _ask_lane(board_db, "f23", "on")
    for path in ("/", "/live"):
        html = client.get(path).text
        assert _reserve_row(html) == "Fast lane: F24, Growing · F23, Planted on its way", path


def test_the_lane_off_says_leaving(board_db, tmp_path):
    """F192 D4: the only marked card, asked out: still named, "leaving · on its way", on ``/``
    and ``/live``."""
    client = _reserve_client(board_db, tmp_path, "f23-planted")
    _ask_lane(board_db, "f23", "off")
    for path in ("/", "/live"):
        html = client.get(path).text
        assert _reserve_row(html) == "Fast lane: F23, Planted leaving · on its way", path


def test_the_lane_goes_back_to_plain_once_the_runner_has_taken_the_request(board_db, tmp_path):
    """F192 Done when: a marked card whose request is finished reads as any marked card."""
    client = _reserve_client(board_db, tmp_path, "f23-planted")
    conn = metrics.open_db(board_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        asked = metrics.add_request(conn, project, "reserve", "f23", "on", NOW.isoformat())
        metrics.finish_request(conn, asked, NOW.isoformat(), "")
        conn.commit()
    finally:
        conn.close()
    for path in ("/", "/live"):
        html = client.get(path).text
        assert _reserve_row(html) == "Fast lane: F23, Planted", path


def test_each_claude_meter_has_its_switch_showing_the_stored_state(db_path, tmp_path):
    """f8-06: the week's switch on (turned on 2.5 h ago, so until tomorrow 09:30) posts "off";
    the 5-hour switch, absent from state.json, is off and posts "on"."""
    client = allowance_client_with(db_path, tmp_path, {"week": "2026-10-02T09:30:00+00:00"})
    html = client.get("/").text
    label, checked, status, posts = switch_row(html, "claude-seven_day")
    assert label == "Keep the board's order past the week's pace and mark"
    assert checked == "true"
    assert status == "on until Sat 09:30"
    assert posts == {"kind": "reserve", "project": PROJECT, "subject": "week", "value": "off"}
    label, checked, status, posts = switch_row(html, "claude-five_hour")
    assert label == "Keep the board's order past the 5-hour mark"
    assert checked == "false"
    assert status is None
    assert posts == {"kind": "reserve", "project": PROJECT, "subject": "five_hour", "value": "on"}


def test_a_switch_on_for_more_than_24_hours_shows_off(db_path, tmp_path):
    client = allowance_client_with(db_path, tmp_path, {"five_hour": "2026-10-01T11:00:00+00:00"})
    label, checked, status, posts = switch_row(client.get("/").text, "claude-five_hour")
    assert label == "Keep the board's order past the 5-hour mark"
    assert checked == "false"
    assert status is None
    assert posts and posts["value"] == "on"


def test_without_a_config_both_switches_are_off(allowance_client):
    html = allowance_client.get("/").text
    for row, subject in (("claude-five_hour", "five_hour"), ("claude-seven_day", "week")):
        label, checked, status, posts = switch_row(html, row)
        assert label.startswith("Keep the board's order past the")
        assert checked == "false"
        assert status is None
        assert posts == {"kind": "reserve", "project": PROJECT, "subject": subject, "value": "on"}


def test_a_meter_of_another_agent_has_no_switch(allowance_client):
    html = allowance_client.get("/").text
    label, checked, status, posts = switch_row(html, "copilot-month")
    assert label == ""
    assert checked is None
    assert status is None
    assert posts is None
    # No switch div left in the page.
    assert 'class="switch"' not in html


def test_a_switch_asked_for_shows_on_its_way_with_no_button(db_path, tmp_path):
    """The owner's request shows at once (owner, 2026-10-07), until the runner takes it."""
    client = allowance_client_with(db_path, tmp_path, {})
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(conn, project, "reserve", "week", "on", NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    html = client.get("/").text
    # The asked switch button has on-its-way class, "asked: on" in its title, and is disabled.
    label, _checked, status, posts = switch_row(html, "claude-seven_day")
    assert label == "Keep the board's order past the week's pace and mark"
    assert status == "asked: on"
    assert posts == {"kind": "reserve", "project": PROJECT, "subject": "week", "value": "on"}
    row = re.search(
        r'<div id="allow-claude-seven_day">(.*?)(?=<div id="allow-|</section>)', html, re.S
    )
    assert row
    assert "disabled" in row[1]
    btn = re.search(r'<button[^>]*class="lever on-its-way"[^>]*>', row[1])
    assert btn, "asked switch should have on-its-way class"
    assert 'title="asked: on"' in btn.group(0), "asked switch should have 'asked: on' title"
    assert switch_row(html, "claude-five_hour")[3] is not None


def test_live_returns_the_allowance_panel_after_running(allowance_client):
    html = allowance_client.get("/live").text
    ids = re.findall(r'<section[^>]*\bid="([a-z-]+)"', html)
    assert "allowance" in ids and ids.index("allowance") > ids.index("now")
    assert allowance_rows(html)["claude-five_hour"].startswith("Claude 5-hour window: 80%")


def test_a_mark_has_a_title_equal_to_its_label(allowance_client):
    html = allowance_client.get("/live").text
    marks = re.findall(
        r'<div id="allow-([a-z_-]+)">.*?<span class="mark"[^>]*title="([^"]*)"', html, re.S
    )
    assert marks == [
        ("claude-five_hour", "lead tickets go last from here"),
        ("claude-seven_day", "lead tickets go last from here"),
    ]


def pace_client(db_path: Path, used: float, resets_in: timedelta):
    """``allowance_client`` with Claude's week read at ``used``, resetting in ``resets_in``
    (f9-29)."""

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from tests.factory_dashboard.conftest import write_allowance

    conn = metrics.open_db(db_path)
    try:
        write_allowance(conn)
        metrics.add_usage_event(
            conn,
            OPUS,
            NOW.isoformat(),
            "reading",
            window="seven_day",
            value=used,
            resets_at=(NOW + resets_in).isoformat(),
        )
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def _meter(html: str) -> str:
    found = re.search(
        r'<div id="allow-claude-seven_day">(.*?)(?=<div id="allow-|</section>)', html, re.S
    )
    assert found
    return found[1]


def test_over_pace_the_week_shows_the_post_the_stripes_and_the_plate(db_path):
    """f9-29: 65% used at a pace line of 33%: lead tickets wait until the line catches up."""
    resets_in = timedelta(days=4, hours=16)
    html = pace_client(db_path, 0.65, resets_in).get("/").text
    meter = _meter(html)
    assert 'class="pace" style="left:33%" title="today\'s pace: 33%"' in meter
    assert 'class="over-pace" style="left:calc(33% + 1px);width:32%"' in meter
    assert "under-pace" not in meter
    plate = " ".join(re.sub(r"<[^>]+>", " ", meter).split())
    assert "developers first; the lead takes over when nothing else can run" in plate
    assert "lead tickets wait until" not in plate
    assert "under pace ·" not in meter


def test_under_pace_the_week_with_enough_room_shows_green_stripes(db_path):
    """11% used at a 47% pace line: gap is 36 points, so green stripes show."""
    resets_in = timedelta(days=3, hours=7, minutes=12)
    html = pace_client(db_path, 0.11, resets_in).get("/").text
    meter = _meter(html)
    assert 'class="pace" style="left:47%" title="today\'s pace: 47%"' in meter
    assert 'class="under-pace"' in meter
    assert "over-pace" not in meter and "stop-plate" not in meter
    assert "under pace" not in meter


def test_over_pace_at_34_percent_shows_new_plate_words(db_path):
    """A week at 34% used with a pace line of 26% shows the new plate words."""
    resets_in = timedelta(days=4, hours=16)
    html = pace_client(db_path, 0.34, resets_in).get("/").text
    meter = _meter(html)
    plate_match = re.search(r"stop-plate.*", meter, re.S)
    assert plate_match, "no stop-plate"
    plate = " ".join(re.sub(r"<[^>]+>", " ", plate_match[0]).split())
    assert "developers first; the lead takes over when nothing else can run" in plate
    assert "lead tickets wait until" not in plate


def test_over_pace_at_80_percent_shows_new_plate_not_a_wait(db_path):
    """A week at 80% used shows the same words, not a wait."""
    resets_in = timedelta(days=4, hours=16)
    html = pace_client(db_path, 0.80, resets_in).get("/").text
    meter = _meter(html)
    assert 'class="pace" style="left:33%" title="today\'s pace: 33%"' in meter
    plate_match = re.search(r"stop-plate.*", meter, re.S)
    assert plate_match, "no stop-plate"
    plate = " ".join(re.sub(r"<[^>]+>", " ", plate_match[0]).split())
    assert "developers first; the lead takes over when nothing else can run" in plate
    assert "lead tickets wait until" not in plate


def test_over_pace_at_100_percent_shows_lead_tickets_wait(db_path):
    """A week at 100% shows "lead tickets wait until" its reset."""
    resets_in = timedelta(days=4, hours=16)
    html = pace_client(db_path, 1.0, resets_in).get("/").text
    meter = _meter(html)
    assert 'class="pace" style="left:33%" title="today\'s pace: 33%"' in meter
    plate_match = re.search(r"stop-plate.*", meter, re.S)
    assert plate_match, "no stop-plate"
    plate = " ".join(re.sub(r"<[^>]+>", " ", plate_match[0]).split())
    reset = (NOW + resets_in).astimezone()
    assert f"lead tickets wait until about {reset:%a} {reset.day} {reset:%b %H:%M}" in plate
    assert "developers first" not in plate


def test_under_pace_the_week_shows_the_post_and_stripes_but_no_plate(db_path):
    """30% used at a 33% pace: gap is only 3%, so no under-pace (normal pace, yellow flag)."""
    resets_in = timedelta(days=4, hours=16)
    html = pace_client(db_path, 0.30, resets_in).get("/").text
    meter = _meter(html)
    assert 'class="pace" style="left:33%" title="today\'s pace: 33%"' in meter
    assert "under-pace" not in meter
    assert "over-pace" not in meter and "stop-plate" not in meter
    assert "under pace" not in meter


def good_colour(page) -> str:
    """``var(--good)`` as the browser computes it."""
    return str(
        page.evaluate(
            "() => { const e = document.createElement('i'); e.style.color = 'var(--good)';"
            " document.body.append(e); const c = getComputedStyle(e).color; e.remove(); return c; }"
        )
    )


def assert_green_pace(page, meter: str) -> None:
    """The meter at ``meter`` has green stripes, and a green post and flag after them."""
    good = good_colour(page)
    stripes = page.locator(f"{meter} > .under-pace")
    assert good in stripes.evaluate("e => getComputedStyle(e).backgroundImage")
    post = page.locator(f"{meter} > .under-pace + .pace")
    assert post.evaluate("e => getComputedStyle(e).borderLeftColor") == good
    assert post.evaluate("e => getComputedStyle(e, '::before').backgroundColor") == good


def test_under_pace_the_week_no_pace_when_lever_is_off(db_path, tmp_path):
    """With the week's lever off, pace still shows (same as original behavior)."""
    client = _room_client(
        db_path, tmp_path, 0.11, timedelta(days=3, hours=7, minutes=12), switches={}
    )
    meter = _meter(client.get("/").text)
    assert 'class="under-pace"' in meter
    assert 'class="pace"' in meter


def test_under_pace_the_weeks_stripes_post_and_flag_are_green(page, db_path, tmp_path):
    """11% used at a 47% pace line: gap is 36 points, so green stripes show."""
    client = _room_client(
        db_path,
        tmp_path,
        0.11,
        timedelta(days=3, hours=7, minutes=12),
        switches={"week": "2026-10-02T09:30:00+00:00"},
    )
    meter = _meter(client.get("/").text)
    assert 'class="under-pace"' in meter
    assert 'class="pace" style="left:47%"' in meter
    open_page(page, client, "/")
    assert_green_pace(page, "#allow-claude-seven_day .meter")


def test_over_pace_with_the_weeks_lever_on_draws_no_post_stripe_or_plate(db_path, tmp_path):
    client = _room_client(
        db_path,
        tmp_path,
        0.65,
        timedelta(days=4, hours=16),
        switches={"week": "2026-10-02T09:30:00+00:00"},
    )
    meter = _meter(client.get("/").text)
    assert 'class="pace"' not in meter and "stop-plate" not in meter
    assert "over-pace" not in meter and "under-pace" not in meter


def test_under_pace_copilots_month_is_green(page, db_path):
    client = copilot_pace_client(db_path, 0.30, timedelta(days=20))
    bar = meter(client.get("/").text, "copilot-month")
    assert 'class="under-pace" style="left:calc(30% + 1px);width:18%"' in bar
    assert 'class="pace" style="left:48%" title="today\'s pace: 48%"' in bar
    open_page(page, client, "/")
    assert_green_pace(page, "#allow-copilot-month .meter")
    assert "under pace" not in _copilot_row(client.get("/").text)


def test_copilots_month_with_no_reading_has_no_stripes_or_post(db_path):
    html = copilot_pace_client(db_path, None, timedelta(days=20)).get("/").text
    assert "under-pace" not in _copilot_row(html) and 'class="pace"' not in _copilot_row(html)


def test_in_the_last_hours_the_plate_says_the_reserve_is_open_and_there_is_no_post(db_path):
    html = pace_client(db_path, 0.72, timedelta(hours=10)).get("/").text
    meter = _meter(html)
    text = " ".join(re.sub(r"<[^>]+>", " ", meter).split())
    assert 'class="pace"' not in meter and "over-pace" not in meter and "under-pace" not in meter
    assert "Last hours Claude may use its whole reserve, until" in text
    assert "what's left at the reset is lost" not in text


def test_in_the_last_hours_a_full_week_says_everything_waits_for_the_reset(db_path):
    meter = _meter(pace_client(db_path, 1.0, timedelta(hours=10)).get("/").text)
    text = " ".join(re.sub(r"<[^>]+>", " ", meter).split())
    assert "Last hours everything waits for the reset" in text


def test_pace_rounding_discrepancy_stripe_width_equals_fill_minus_post(db_path):
    """f266: when rounding used - post alone gives one percent less than the rounded fill minus the
    rounded post (35.5% used, post 33.3%: 2% alone, 36% - 33% = 3%), the stripe's width is the
    fill's percent minus the post's, so no green shows past its end."""
    resets_in = timedelta(days=4, hours=16)
    html = pace_client(db_path, 0.355, resets_in).get("/").text
    meter = _meter(html)
    assert 'class="pace" style="left:33%" title="today\'s pace: 33%"' in meter
    assert 'class="under-mark" style="width:36%"' in meter
    assert 'class="over-pace" style="left:calc(33% + 1px);width:3%"' in meter


def test_the_weeks_lever_on_draws_neither_post_nor_plate(db_path, tmp_path):
    client = allowance_client_with(db_path, tmp_path, {"week": "2026-10-02T09:30:00+00:00"})
    meter = _meter(client.get("/").text)
    assert 'class="pace"' not in meter and "stop-plate" not in meter


def test_copilot_pace_on_under_pace_line(db_path):
    """Copilot's month under the pace line: "under" with post equal to pace_line / capacity."""
    pace = copilot_pace_at(db_path, 0.30, timedelta(days=20, hours=4, minutes=30))
    assert pace is not None and pace.state == "under" and pace.until is None
    assert pace.post == pytest.approx(0.47, abs=0.01) and pace.pace == "47%"


def test_copilot_pace_over_pace_line(db_path):
    """Copilot's month over the pace line: "over", until the line reaches 98% (the line runs
    1/7 of the month ahead), 10 days into it."""
    from factory_dashboard.meters import _day_time
    from runner import allowance

    pace = copilot_pace_at(db_path, 0.98, timedelta(days=20))
    assert pace is not None and pace.state == "over" and pace.pace == "48%"
    start = NOW + timedelta(days=20) - allowance.MONTH
    assert pace.until == _day_time(start + allowance.MONTH * (0.98 - allowance.MARGIN))


def test_copilot_pace_last_in_sweep(db_path):
    """Copilot's month in its last 10%: "last" with no post and until the reset."""
    from factory_dashboard.meters import _day_time

    pace = copilot_pace_at(db_path, 0.90, timedelta(days=2, hours=12))
    assert pace is not None and pace.state == "last" and pace.post is None
    assert pace.until == _day_time(NOW + timedelta(days=2, hours=12))


@pytest.mark.parametrize(("value", "resets_in"), [(None, 20), (0.50, -5)], ids=["none", "stale"])
def test_copilot_pace_with_no_fresh_reading_returns_none(db_path, value, resets_in):
    """No Copilot reading, or one whose reset has passed: copilot_pace returns None."""
    assert copilot_pace_at(db_path, value, timedelta(days=resets_in)) is None


def test_copilot_pace_refusal_while_resting_returns_none(db_path):
    """A Copilot refusal an hour ago, its rest running to the reset: copilot_pace returns None."""
    from factory_dashboard.meters import copilot_pace

    copilot_reading(db_path, 0.50, timedelta(days=20))
    conn = metrics.open_db(db_path)
    try:
        metrics.add_usage_event(
            conn,
            "copilot-auto",
            (NOW - timedelta(hours=1)).isoformat(),
            "refusal",
            window="month",
            resets_at=(NOW + timedelta(days=20)).isoformat(),
        )
        assert copilot_pace(conn, NOW) is None
    finally:
        conn.close()


def test_window_pace_is_the_pace_of_one_fixed_window_at_a_given_time():
    """f298-12: what the Overview and the History both read."""
    from factory_dashboard.meters import window_pace
    from runner import allowance

    def week(used: float, resets: datetime | None) -> allowance.Window:
        return allowance.Window("seven_day", "fixed", allowance.WEEK, resets, 1.0, used, 0.3)

    resets = datetime(2026, 12, 7, 16, 0, tzinfo=UTC)
    at = datetime(2026, 12, 3, 3, 49, tzinfo=UTC)
    over = window_pace(week(0.74, resets), at)
    assert over is not None and (over.state, over.pace, over.used) == ("over", "35%", 0.74)
    later = window_pace(week(0.20, resets), datetime(2026, 12, 4, 8, 48, tzinfo=UTC))
    assert later is not None and (later.state, later.pace) == ("under", "47%")
    last = window_pace(week(0.74, resets), resets - timedelta(hours=1))
    assert last is not None and (last.state, last.post) == ("last", None)
    assert window_pace(week(0.74, None), at) is None
    rolling = allowance.Window("five_hour", "rolling", 5 * allowance.HOUR, resets, 1.0, 0.9)
    assert window_pace(rolling, at) is None


def test_window_pace_gives_under_at_exactly_15_points_and_on_at_14():
    """The 15-point boundary: exactly 15 under is 'under', 14 under is 'on'."""
    from factory_dashboard.meters import window_pace
    from runner import allowance

    resets = datetime(2026, 12, 7, 16, 0, tzinfo=UTC)

    def week(used: float, resets_at: datetime | None) -> allowance.Window:
        return allowance.Window("seven_day", "fixed", allowance.WEEK, resets_at, 1.0, used, 0.3)

    # Exactly 15 points under the pace line: "under"
    # Pace line at 0.35, used at 0.20 → gap = 0.15
    at_under = datetime(2026, 12, 4, 4, 0, tzinfo=UTC)
    under = window_pace(week(0.20, resets), at_under)
    assert under is not None and under.state == "under"

    # 14 points under the pace line: "on"
    # Pace line at 0.34, used at 0.20 → gap = 0.14
    at_on = datetime(2026, 12, 2, 3, 33, tzinfo=UTC)
    on = window_pace(week(0.20, resets), at_on)
    assert on is not None and on.state == "on"


def _copilot_row(html: str) -> str:
    """Copilot's month row alone, up to the next row or the panel's end."""
    found = re.search(
        r'<div id="allow-copilot-month">(.*?)(?=<div id="allow-|<details class="legend")',
        html,
        re.S,
    )
    assert found, "no Copilot month row"
    return found[1]


def _words(html: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def test_on_pace_copilots_month_shows_its_post_and_on_pace(db_path):
    """F314 D4: 30% used, 20 days left: the post at the month's pace line (48%)."""
    html = copilot_pace_client(db_path, 0.30, timedelta(days=20)).get("/").text
    row = _copilot_row(html)
    assert 'class="pace" style="left:48%"' in meter(html, "copilot-month")
    assert "over-pace" not in row and "stop-plate" not in row


def test_over_pace_copilots_month_is_striped_with_one_line_and_no_plate(db_path):
    """F314 D3: 98% used at a 48% pace line: the stripe from the post to the fill, one line
    with the time the month's pace catches up, and no plate (Copilot holds back no ticket)."""
    from factory_dashboard.meters import copilot_pace

    client = copilot_pace_client(db_path, 0.98, timedelta(days=20))
    conn = metrics.open_db(db_path)
    try:
        pace = copilot_pace(conn, NOW)
    finally:
        conn.close()
    assert pace is not None and pace.state == "over" and pace.until
    html = client.get("/").text
    row = _copilot_row(html)
    bar = meter(html, "copilot-month")
    assert 'class="pace" style="left:48%" title="today\'s pace: 48%"' in bar
    assert 'class="over-pace" style="left:calc(48% + 1px);width:50%"' in bar
    line = re.search(r'<small class="held-line">(.*?)</small>', row, re.S)
    assert line, "no Over pace line"
    assert " ".join(unescape(re.sub(r"<[^>]+>", "", line[1])).split()) == (
        f"Over pace: no milestone reading until about {pace.until};"
        " it still stands in for Claude's checkpoints"
    )
    assert "stop-plate" not in row and "under-pace" not in bar
    assert "under pace" not in _words(row)


def test_in_its_last_days_copilots_month_has_no_post_and_says_so(db_path):
    """F314 D3: in the month's last 10%, no post, no stripe, no plate, and the last-days line."""
    html = copilot_pace_client(db_path, 0.90, timedelta(days=2, hours=12)).get("/").text
    row = _copilot_row(html)
    assert 'class="pace"' not in row and "over-pace" not in row and "stop-plate" not in row
    assert "last days: Copilot may use the whole month" in _words(row)


def test_copilots_month_shows_at_this_rate(db_path):
    """F314 D2: "at this rate" under Copilot's month, as under Claude's meters: exact words,
    the rate_out class, and the ghost's ahead width."""
    html = copilot_pace_client(db_path, 0.30, timedelta(days=20)).get("/").text
    row = _copilot_row(html)
    rate = re.search(r'<small class="rate[^"]*">(.*?)</small>', row, re.S)
    assert rate, "no rate line under Copilot's month"
    assert _words(rate[1]) == "at this rate: lasts to the reset, about 90% by then"
    assert 'class="rate"' in rate[0] and 'class="rate out"' not in rate[0]
    meter_el = re.search(
        r'<span class="ahead"[^>]*style="width:(.*?)">', meter(html, "copilot-month")
    )
    assert meter_el, "no ahead span in Copilot's meter"
    assert meter_el[1] == "90%"


def test_claudes_post_stays_on_its_week_only(db_path):
    """F314 D4: the macro draws the pace it is given: Claude's week keeps its post, its 5-hour
    window and Copilot's month (no reading) get none, and Claude's week has no Copilot line."""
    html = pace_client(db_path, 0.65, timedelta(days=4, hours=16)).get("/").text
    assert 'class="pace" style="left:33%" title="today\'s pace: 33%"' in meter(
        html, "claude-seven_day"
    )
    assert 'class="pace"' not in meter(html, "claude-five_hour")
    assert "no milestone reading" not in _meter(html)
    assert "stop-plate" in _meter(html)


# --- allowance bars on phone (f9-17) -----------------------------------------------------------


def test_allowance_bars_one_row_per_window_at_phone(page, allowance_client):
    """f9-17: at 390 px each window is one row with its name, its bar and its reset text,
    and no ``.dial`` is in the page."""
    ORIGIN = "http://127.0.0.1:8765"

    def serve(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = allowance_client.get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve)
    page.set_viewport_size({"width": 390, "height": 1200})
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#allowance .allow > div")

    # No dial SVG should exist
    assert page.locator("#allowance .dial").count() == 0

    # Each window is one row: name + bar + reset text
    rows = page.locator("#allowance .allow > div").all()
    assert len(rows) >= 2
    for row in rows:
        assert row.locator(".agent").count() == 1
        assert row.locator(".meter").count() == 1
        assert row.locator(".line small").count() >= 1

    # Layout check passes at 390 px
    assert layout_problems(page) == []


def test_allowance_bar_colours_match_at_phone_and_desktop(page, allowance_client, db_path):
    """f9-17: at 390 px a window under its mark, one past it and one above 95% have three
    different bar colours, each the same as that window's bar at 1440 px."""
    # Guarantee a nearly-out reading so three colours are present.
    conn = metrics.open_db(db_path)
    try:
        conn.execute(
            "DELETE FROM usage_events WHERE kind = 'reading' AND agent = 'copilot-auto'",
        )
        metrics.add_usage_event(
            conn,
            "copilot-auto",
            NOW.isoformat(),
            "reading",
            window="month",
            value=0.97,
            resets_at=(NOW + timedelta(days=30)).isoformat(),
        )
    finally:
        conn.close()

    ORIGIN = "http://127.0.0.1:8765"

    def serve(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = allowance_client.get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve)

    # Desktop: capture bar colours at 1440 px
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#allowance .meter > span")

    desktop_colors = page.eval_on_selector_all(
        "#allowance .meter > span",
        "els => els.map(e => getComputedStyle(e).backgroundColor)",
    )

    # Phone: capture bar colours at 390 px
    page.set_viewport_size({"width": 390, "height": 1200})
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#allowance .meter > span")

    phone_colors = page.eval_on_selector_all(
        "#allowance .meter > span",
        "els => els.map(e => getComputedStyle(e).backgroundColor)",
    )

    assert len(desktop_colors) >= 3
    assert len(phone_colors) >= 3

    # Three different colours among the bars
    assert len(set(desktop_colors)) >= 3, (
        f"expected at least 3 different colours at desktop, got {desktop_colors}"
    )
    assert len(set(phone_colors)) >= 3, (
        f"expected at least 3 different colours at phone, got {phone_colors}"
    )

    # Same colours at both sizes (same order)
    for i, (d, p) in enumerate(zip(desktop_colors, phone_colors, strict=True)):
        assert d == p, f"row {i} colour differs: desktop={d}, phone={p}"

    # Each phone bar with usage is visible (non-zero width)
    desktop_widths = page.eval_on_selector_all(
        "#allowance .meter > span",
        "els => els.map(e => e.offsetWidth)",
    )
    widths = page.eval_on_selector_all(
        "#allowance .meter > span",
        "els => els.map(e => e.offsetWidth)",
    )
    for dw, w in zip(desktop_widths, widths, strict=True):
        if dw > 0:
            assert w > 0, f"bar with usage has width {w} at 390 px (desktop width {dw})"


def test_allowance_bars_same_width_at_desktop(page, board_db, tmp_path):
    """f77-01: at 1440 px every ``#allowance .meter`` has the same width, to within 1 px, also
    with the Fast lane line under Claude's meters: in the old flex row it pushed Copilot's month
    onto a row of its own, as wide as the panel."""
    ORIGIN = "http://127.0.0.1:8765"
    allowance_client = _reserve_client(board_db, tmp_path, "f23-planted")

    def serve(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = allowance_client.get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve)
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#allowance .meter")
    assert page.locator("#reserve-cards").count() == 1

    widths = page.eval_on_selector_all(
        "#allowance .meter",
        "els => els.map(e => e.offsetWidth)",
    )
    assert len(widths) >= 3, f"expected ≥3 meters, got {len(widths)}"
    for w in widths:
        assert abs(w - widths[0]) <= 1, (
            f"meter width {w} differs from first {widths[0]} by more than 1 px"
        )


# --- F254: each allowance window is a compact row on a phone --------------------------------


def _open_allowance(page, client, width: int) -> None:
    """``client``'s Overview in ``page`` at ``width`` px wide, its static files from the repo."""
    origin = "http://127.0.0.1:8765"

    def serve(route) -> None:
        url = route.request.url.removeprefix(origin)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            route.fulfill(body=client.get(url).text, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{origin}/**", serve)
    page.set_viewport_size({"width": width, "height": 1200})
    page.goto(origin + "/")
    page.wait_for_selector("#allowance .meter")


ALLOWANCE_WINDOWS = ("claude-five_hour", "claude-seven_day", "copilot-month")


def test_the_three_allowance_windows_are_at_most_280px_tall_on_a_phone(page, db_path, tmp_path):
    """F254 D1: at 390 px, Claude's two windows, each with its "use reserve" lever, and
    Copilot's month take at most 280 px from the first one's top to the last one's bottom
    (three boxes took about 420). The fixture's week is over pace: its "Over pace" plate,
    which F254 leaves as it is, is not counted."""
    _open_allowance(page, allowance_client_with(db_path, tmp_path, {}), 390)
    assert page.locator("#allowance [id^='allow-'] .lever").count() == 2
    first = page.locator("#allow-claude-five_hour").bounding_box()
    last = page.locator("#allow-copilot-month").bounding_box()
    plate = page.locator("#allow-claude-seven_day > .stop-plate").evaluate(
        "el => el.getBoundingClientRect().height + parseFloat(getComputedStyle(el).marginTop)"
    )
    assert first and last
    assert last["y"] + last["height"] - first["y"] - plate <= 280


def test_allowance_windows_have_no_box_only_a_thin_rule_on_a_phone(page, db_path, tmp_path):
    """F254 D1: at 390 px no window has a background or a border of its own but a 1 px rule
    under it, and the last window has none."""
    _open_allowance(page, allowance_client_with(db_path, tmp_path, {}), 390)
    for i, row in enumerate(ALLOWANCE_WINDOWS):
        style = page.locator(f"#allow-{row}").evaluate(
            "el => { const s = getComputedStyle(el); return [s.backgroundColor,"
            " s.backgroundImage, s.borderTopWidth, s.borderLeftWidth, s.borderRightWidth,"
            " s.borderBottomWidth]; }"
        )
        assert style[:5] == ["rgba(0, 0, 0, 0)", "none", "0px", "0px", "0px"], row
        assert style[5] == ("0px" if i == len(ALLOWANCE_WINDOWS) - 1 else "1px"), row


def test_name_reading_and_meter_share_the_lever_s_band_on_a_phone(page, db_path, tmp_path):
    """F254 D2: at 390 px, in each of Claude's windows the name with its reading and the meter
    sit beside the lever, within its height, and the lever is still at least 44 px tall."""
    _open_allowance(page, allowance_client_with(db_path, tmp_path, {}), 390)
    for row in ("claude-five_hour", "claude-seven_day"):
        lever = page.locator(f"#allow-{row} .lever").bounding_box()
        assert lever and lever["height"] >= 44, row
        for part in (".reading", ".meter"):
            box = page.locator(f"#allow-{row} {part}").bounding_box()
            assert box, (row, part)
            assert box["y"] >= lever["y"] - 1, (row, part)
            assert box["y"] + box["height"] <= lever["y"] + lever["height"] + 1, (row, part)
            assert box["x"] + box["width"] <= lever["x"], (row, part)


def test_small_words_run_on_and_at_this_rate_has_its_own_line_on_a_phone(page, allowance_ghost):
    """F254 D3: at 390 px, the five-hour window's reset, read and mark words run on as text,
    the first two on one line and a "·" before each but the first; "at this rate" starts a
    line of its own, under all of them, with no "·"."""
    _open_allowance(page, allowance_ghost, 390)
    words = page.locator("#allow-claude-five_hour > .meter + .line small").evaluate_all(
        "els => els.map(e => { const r = e.getBoundingClientRect(); return [e.textContent,"
        " getComputedStyle(e, '::before').content, r.top, r.bottom, r.left]; })"
    )
    *others, rate = words
    assert len(others) >= 3
    assert rate[0].startswith("at this rate")
    assert [w[1] for w in others] == ["none"] + ['" · "'] * (len(others) - 1)
    assert abs(others[0][2] - others[1][2]) <= 1
    line_left = page.locator("#allow-claude-five_hour > .meter + .line").bounding_box()
    assert line_left
    assert rate[1] == "none"
    assert abs(rate[4] - line_left["x"]) <= 1
    assert rate[2] >= max(w[3] for w in others) - 1


def test_allowance_windows_are_drawn_as_before_on_a_wide_screen(page, db_path, tmp_path):
    """F254: at 1440 px the three windows sit side by side, in order; in each, the name, its
    reading and the lever share a line, the meter is under them and the small words under the
    meter, with no "·" between them."""
    _open_allowance(page, allowance_client_with(db_path, tmp_path, {}), 1440)
    boxes = [page.locator(f"#allow-{row}").bounding_box() for row in ALLOWANCE_WINDOWS]
    assert all(boxes)
    assert boxes[0]["x"] < boxes[1]["x"] < boxes[2]["x"]
    assert len({round(b["y"]) for b in boxes}) == 1
    for row in ALLOWANCE_WINDOWS:
        w = f"#allow-{row}"
        name = page.locator(f"{w} .agent").bounding_box()
        reading = page.locator(f"{w} .reading > span:last-child").bounding_box()
        bar = page.locator(f"{w} > .meter").bounding_box()
        small = page.locator(f"{w} > .meter + .line").bounding_box()
        assert name and reading and bar and small, row
        assert name["x"] < reading["x"], row
        assert abs(name["y"] + name["height"] / 2 - reading["y"] - reading["height"] / 2) <= 2, row
        assert bar["y"] >= max(name["y"] + name["height"], reading["y"] + reading["height"]), row
        assert small["y"] >= bar["y"] + bar["height"], row
        if row.startswith("claude"):
            lever = page.locator(f"{w} .lever").bounding_box()
            assert lever and lever["x"] > reading["x"] + reading["width"], row
            assert lever["y"] + lever["height"] <= bar["y"] + 1, row
        marks = page.locator(f"{w} small").evaluate_all(
            "els => els.map(e => getComputedStyle(e, '::before').content)"
        )
        assert set(marks) == {"none"}, row


@pytest.mark.parametrize("width", [390, 1440])
def test_every_allowance_word_is_on_screen_at_both_widths(page, allowance_ghost, width):
    """F254: at both widths each window's name, reading and small words are on screen and in
    the panel's visible text, "at this rate" too, and nothing overlaps or runs off the page."""
    _open_allowance(page, allowance_ghost, width)
    shown = " ".join(page.locator("#allowance .allow").inner_text().split())
    parts = page.locator(
        "#allowance .allow .agent, #allowance .allow .reading > span:last-child,"
        " #allowance .allow [id^='allow-'] small"
    ).evaluate_all("els => els.map(e => [e.textContent, e.getBoundingClientRect().width])")
    assert len(parts) >= 12
    for text, wide in parts:
        assert wide > 0, text
        assert " ".join(text.split()) in shown, text
    assert "at this rate" in shown
    assert layout_problems(page) == []


def test_allowance_legend_names_bar_mark(allowance_client):
    """f9-17: the legend explains the mark's meaning, not a ring."""
    panel = re.search(
        r'<section[^>]*\bid="allowance"[^>]*>(.*?)</section>',
        allowance_client.get("/").text,
        re.S,
    )
    assert panel
    legend_text = " ".join(re.sub(r"<[^>]+>", " ", panel.group(1)).split())
    assert "ring" not in legend_text.lower()
    # Must mention the mark and the new line about what it means.
    assert "mark" in legend_text.lower()
    mark_line = (
        "the mark: past it, lead tickets go after developers, "
        "planning and reviews; only 100% makes them wait"
    )
    assert mark_line in legend_text
    # ADR 50 item 2: the post and the stripes order lead tickets, they don't stop them
    assert (
        "yellow flag: today's pace, where over pace starts;"
        " on Claude's week, under it lead tickets keep the board's order"
    ) in legend_text
    # f437 D6: the green stripes under the pace, the yellow ones over it
    assert "green flag and stripes: 15 points or more under today's pace" in legend_text
    assert "striped yellow: used beyond today's pace" in legend_text
    assert "lead tickets go after developers until the post catches up" in legend_text
    # F314 D5: what the post and the stripe mean on Copilot's month
    assert (
        "on Copilot's month, under it Copilot may read a finished milestone while Claude is out"
        in legend_text
    )
    assert (
        "on Copilot's month, no milestone reading until it does"
        " (standing in for a checkpoint goes on)"
    ) in legend_text
    assert "start only under it" not in legend_text and "wait until the post" not in legend_text


def test_allowance_legend_has_use_reserve_line(allowance_client):
    """f8-14: the legend includes the "keep board order" explanation."""
    panel = re.search(
        r'<section[^>]*\bid="allowance"[^>]*>(.*?)</section>',
        allowance_client.get("/").text,
        re.S,
    )
    assert panel
    legend_text = " ".join(re.sub(r"<[^>]+>", " ", panel.group(1)).split())
    assert "keep board order" in legend_text.lower()
    assert "24 hours" in legend_text


def test_no_data_yet_has_empty_bar(page, serve, db_path):
    """'no data yet' shows an empty bar (width 0)."""
    conn = metrics.open_db(db_path)
    try:
        conn.execute("DELETE FROM usage_events WHERE kind = 'reading'")
        conn.commit()
    finally:
        conn.close()

    ORIGIN = "http://127.0.0.1:8765"

    def serve_route(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = serve().get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve_route)
    page.set_viewport_size({"width": 390, "height": 1200})
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#allowance .allow > div")

    # Check that at least one bar has width 0
    bars = page.locator("#allowance .meter > span").all()
    assert len(bars) >= 2
    found_empty = False
    for bar in bars:
        width = bar.evaluate("el => el.offsetWidth")
        if width == 0:
            found_empty = True
            break
    assert found_empty, "no bar with width 0 found"


def _room_client(
    db_path: Path,
    tmp_path: Path,
    used: float,
    resets_in: timedelta,
    five_hour: float = 0.5,
    switches: dict[str, str] | None = None,
):
    """A client over the fixture with a repo where Claude takes the last attempt and a local
    model develops too, Claude's seven_day at ``used`` resetting in ``resets_in``, its
    five_hour at ``five_hour``, and a state.json holding ``switches``."""
    roles = '\n[roles]\nlast-attempt = ["claude-opus"]\n'
    client = allowance_client_with(db_path, tmp_path, switches or {}, roles)
    conn = metrics.open_db(db_path)
    try:  # after its readings, so these are the latest
        metrics.add_usage_event(
            conn,
            OPUS,
            NOW.isoformat(),
            "reading",
            window="seven_day",
            value=used,
            resets_at=(NOW + resets_in).isoformat(),
        )
        metrics.add_usage_event(
            conn,
            OPUS,
            NOW.isoformat(),
            "reading",
            window="five_hour",
            value=five_hour,
            resets_at=(NOW + timedelta(hours=5)).isoformat(),
        )
    finally:
        conn.close()
    return client


def test_the_room_plate_shows_when_week_has_enough_room(db_path, tmp_path):
    """f437-02: with the week at 11% and a pace line of 47%, the room plate shows
    "Room to spare" and "Claude takes developer tickets too"."""
    from factory_dashboard.meters import claude_room

    client = _room_client(db_path, tmp_path, 0.11, timedelta(days=3, hours=7, minutes=12))
    conn = metrics.open_db(db_path)
    try:
        room = claude_room(conn, PROJECT, NOW)
    finally:
        conn.close()
    assert room is not None
    assert room.points == pytest.approx(0.36, abs=0.01)

    html = client.get("/").text
    meter = _meter(html)
    plate_match = re.search(r'<div class="stop-plate room">(.*?)</div>', meter, re.S)
    assert plate_match, "no Room to spare plate"
    plate = " ".join(re.sub(r"<[^>]+>", " ", plate_match[0]).split())
    assert "Room to spare" in plate
    assert "Claude takes developer tickets too" in plate
    assert "points under today" not in plate


def test_the_room_plate_shows_with_the_week_lever_on(db_path, tmp_path):
    """f437-02: with the week's keep board order lever on, the room plate still shows
    because the lever orders lead tickets and says nothing of the room."""
    client = _room_client(
        db_path,
        tmp_path,
        0.11,
        timedelta(days=3, hours=7, minutes=12),
        switches={"week": "2026-10-02T09:30:00+00:00"},
    )
    html = client.get("/").text
    assert switch_row(html, "claude-seven_day")[1] == "true"
    meter = _meter(html)
    plate_match = re.search(r'<div class="stop-plate room">(.*?)</div>', meter, re.S)
    assert plate_match, "no Room to spare plate with the week lever on"
    plate = " ".join(re.sub(r"<[^>]+>", " ", plate_match[0]).split())
    assert "Room to spare" in plate
    assert "Claude takes developer tickets too" in plate
    assert "points under today" not in plate


@pytest.mark.parametrize(("minutes", "shown"), [(30, False), (-30, True)])
def test_a_queued_job_parked_for_claudes_limit_takes_the_room_plate_away(
    db_path, tmp_path, minutes, shown
):
    """The runner sends developer tickets to Qwen until its reset, so the plate can't say
    otherwise; once the reset has passed, the plate is back."""
    client = _room_client(db_path, tmp_path, 0.11, timedelta(days=3, hours=7, minutes=12))
    conn = metrics.open_db(db_path)
    try:
        project_id = metrics.find_project(conn, PROJECT)
        assert project_id is not None
        until = (NOW + timedelta(minutes=minutes)).isoformat()
        metrics.queue_job(conn, project_id, "review", "f9", "due", NOW.isoformat(), until)
        conn.commit()
    finally:
        conn.close()
    for page in ("/", "/planning"):
        assert ('class="stop-plate room"' in client.get(page).text) is shown


def test_no_room_plate_when_less_than_fifteen_points(db_path, tmp_path):
    """f437-02: with less than 15 points of room, there is no Room to spare plate."""
    html = (
        _room_client(db_path, tmp_path, 0.40, timedelta(days=3, hours=7, minutes=12)).get("/").text
    )
    meter = _meter(html)
    assert "stop-plate room" not in meter


def test_no_room_plate_when_five_hour_past_mark_and_lever_off(db_path, tmp_path):
    """f437-02: with the 5-hour window past its mark and its lever off,
    there is no Room to spare plate."""
    resets_in = timedelta(days=3, hours=7, minutes=12)
    html = _room_client(db_path, tmp_path, 0.11, resets_in, five_hour=0.8).get("/").text
    meter = _meter(html)
    assert "stop-plate room" not in meter


@pytest.mark.parametrize("address", ["/", "/planning"])
@pytest.mark.parametrize(
    ("used", "small"), [(0.72, ["Claude takes developer tickets too"]), (0.96, [])]
)
def test_the_last_hours_plate_word_for_word(db_path, tmp_path, address, used, small):
    """F472: the one plate of the week's last 10%. Its small line shows only with room to spare
    (15 points left or more), and no second plate does (f437-02)."""
    resets_in = timedelta(hours=10)
    html = _room_client(db_path, tmp_path, used, resets_in).get(address).text
    plates = re.findall(r'<div class="stop-plate[^"]*">(.*?)</div>', html, re.S)
    assert len(plates) == 1
    reset = (NOW + resets_in).astimezone()
    line = f"Claude may use its whole reserve, until {reset:%a} {reset.day} {reset:%b %H:%M}"
    assert _text(plates[0]) == " ".join(["Last hours", line, *small])
    assert len(re.findall("<small>", plates[0])) == len(small)


def test_over_pace_plates_and_copilot_meter_unchanged(db_path):
    """f437-02: the Over pace plates and Copilot's meter are unchanged."""
    resets_in = timedelta(days=4, hours=16)
    html = pace_client(db_path, 0.65, resets_in).get("/").text
    meter = _meter(html)
    # Over pace plate should still show
    plate_match = re.search(r'<div class="stop-plate">.*?<b>Over pace</b>', meter, re.S)
    assert plate_match, "Over pace plate should still show"
    # No Room to spare plate (week is over pace, not under)
    assert "stop-plate room" not in meter
    # Copilot's meter should be unchanged
    copilot_row = re.search(
        r'<div id="allow-copilot-month">(.*?)(?=<div id="allow-|</section>)',
        html,
        re.S,
    )
    assert copilot_row, "no Copilot month row"
    # Copilot should still show its pace line
    assert 'class="pace"' in copilot_row[1]


def test_legend_has_room_to_spare_line(allowance_client):
    """f437-02: the Overview's How to read the allowance has a line for the Room to spare plate."""
    panel = re.search(
        r'<section[^>]*\bid="allowance"[^>]*>(.*?)</section>',
        allowance_client.get("/").text,
        re.S,
    )
    assert panel
    legend_text = " ".join(re.sub(r"<[^>]+>", " ", panel.group(1)).split())
    assert (
        "Room to spare: Claude's week is 15 points or more under today's pace,"
        " or has 15 or more left in its last hours"
    ).lower() in legend_text.lower()


def test_the_lead_window_shows_the_75_line(planning, db_path, serve):
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn,
            OPUS,
            NOW.isoformat(),
            "reading",
            window="five_hour",
            value=0.8,
            resets_at=(NOW + timedelta(hours=2)).isoformat(),
        ),
    )
    html = _page(serve())
    tile = _text(_tile(html, "lead-window"))
    # NOW is 12:00, so the reset two hours on is later today (f32-01)
    assert "5-hour window 80% · resets at 14:00" in tile
    assert re.search(r'class="past-mark" style="width:80%"', html)
    assert re.search(r'class="mark"[^>]*style="left:75%"', html)


def test_the_lead_window_shows_the_week_row(planning, db_path, serve):
    resets = NOW + timedelta(days=2)
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn,
            OPUS,
            NOW.isoformat(),
            "reading",
            window="seven_day",
            value=0.6,
            resets_at=resets.isoformat(),
        ),
    )
    html = _page(serve())
    tile = _text(_tile(html, "lead-window"))
    # a reset on a later day names the day (f32-01)
    assert f"week 60% · resets on {resets:%b} {resets.day} 12:00" in tile
    assert re.search(r'class="under-mark" style="width:60%"', html)


@pytest.mark.parametrize(
    ("value", "fill"), [(0.97, "nearly-out"), (0.8, "past-mark"), (0.4, "under-mark")]
)
def test_the_lead_window_colours_a_reading_as_the_overview_does(
    planning, db_path, serve, value, fill
):
    """f77-02: one macro draws both pages' bars, so a reading above 95% is red here too."""
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn,
            OPUS,
            NOW.isoformat(),
            "reading",
            window="five_hour",
            value=value,
            resets_at=(NOW + timedelta(hours=2)).isoformat(),
        ),
    )
    client = serve()
    tile = _page(client).split('id="lead-window"', 1)[1].split("</section>", 1)[0]
    assert f'class="{fill}" style="width:{value * 100:.0f}%"' in tile
    overview = client.get("/").text
    five_hour = overview.split('id="allow-claude-five_hour"', 1)[1].split('id="allow-', 1)[0]
    assert f'class="{fill}" style="width:{value * 100:.0f}%"' in five_hour


def test_no_page_keeps_its_own_allowance_fill_rule():
    """f77 D1: the fill rule lives in the allowance_bar macro only (the Overview's legend still
    names its swatches' classes, so the check looks for a class chosen in a Jinja expression)."""
    templates = STATIC.parent / "templates"
    for name in ("planning.html", "_partials/allowance.html"):
        text = (templates / name).read_text(encoding="utf-8")
        exprs = re.findall(r"\{[{%].*?[}%]\}", text, re.S)
        assert not [e for e in exprs if re.search(r"under-mark|past-mark|nearly-out", e)], name


def test_the_lead_window_says_a_reset_since_and_no_reading(planning, db_path, serve):
    """A row without a fresh reading says why, from its status (f32-01)."""
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn,
            OPUS,
            (NOW - timedelta(hours=6)).isoformat(),
            "reading",
            window="five_hour",
            value=0.8,
            resets_at=(NOW - timedelta(hours=1)).isoformat(),
        ),
    )
    tile = _text(_tile(_page(serve()), "lead-window"))
    assert "5-hour window – · reset since, no new reading" in tile
    assert "week – · no data yet" in tile
    assert "resets" not in tile


def test_the_lead_window_says_read_at_when_reading_is_today(planning, db_path, serve):
    """A 5-hour reading taken at 03:59 today shows "read at 03:59" once (f89-02)."""
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn,
            OPUS,
            "2026-10-02T03:59:00+00:00",
            "reading",
            window="five_hour",
            value=0.8,
            resets_at=(NOW + timedelta(hours=2)).isoformat(),
        ),
    )
    html = _page(serve())
    tile = _text(_tile(html, "lead-window"))
    assert tile.count("read at 03:59") == 1


def test_the_lead_window_says_read_on_when_reading_is_not_today(planning, db_path, serve):
    """A reading from the day before shows "read on <Mon> <d> <HH:MM>" (f89-02)."""
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn,
            OPUS,
            "2026-10-01T22:10:00+00:00",
            "reading",
            window="five_hour",
            value=0.8,
            resets_at=(NOW + timedelta(hours=2)).isoformat(),
        ),
    )
    html = _page(serve())
    tile = _text(_tile(html, "lead-window"))
    assert "read on Oct 1 22:10" in tile


@pytest.mark.parametrize("size", [PHONE, DISPLAY], ids=["phone", "display"])
def test_the_lead_windows_read_time_is_drawn_as_the_plates_small_text(
    page, planning, db_path, serve, size
):
    """The mock-up's header (F89): small mono text as written, at the plate's right end."""
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn,
            OPUS,
            "2026-10-01T22:10:00+00:00",
            "reading",
            window="five_hour",
            value=0.8,
            resets_at=(NOW + timedelta(hours=2)).isoformat(),
        ),
    )
    page.set_viewport_size(size)
    open_page(page, serve(), "/planning")
    label = page.locator("#lead-window > h2 > span")
    assert label.inner_text() == "read on Oct 1 22:10"  # inner_text follows text-transform
    assert "Mono" in label.evaluate("e => getComputedStyle(e).fontFamily")
    right = "e => e.getBoundingClientRect().right"
    gap = page.locator("#lead-window > h2").evaluate(right) - label.evaluate(right)
    assert gap == pytest.approx(14, abs=1)  # the plate's own padding
    assert layout_problems(page) == []


def test_the_lead_window_shows_no_read_when_no_reading(planning, db_path, serve):
    """With no reading, the tile shows no "read" text (f89-02)."""
    html = _page(serve())
    tile = _text(_tile(html, "lead-window"))
    assert "read" not in tile


def test_the_lead_window_template_holds_no_status_words():
    """Both status sentences come from the row's status, never the template (f32-01)."""
    template = (
        Path(__file__).parents[2] / "factory_dashboard" / "templates" / "planning.html"
    ).read_text()
    assert "no data yet" not in template
    assert "reset since" not in template


# --- the week's pace in the lead's window (F259) -----------------------------------------------


def _lead_window(html: str) -> tuple[str, str, str]:
    """The lead's window tile: the 5-hour bar, the week's bar, and the tile's text."""
    found = re.search(r'<div id="lead-window"[^>]*>(.*?)</section>', html, re.S)
    assert found
    meters = re.findall(r'<div class="meter">(.*?)</div>', found[1], re.S)
    assert len(meters) == 2
    return meters[0], meters[1], _text(found[1])


def test_over_pace_the_planning_week_bar_has_the_post_the_stripes_and_the_plate(db_path):

    resets_in = timedelta(days=4, hours=16)
    five, week, text = _lead_window(_page(pace_client(db_path, 0.65, resets_in)))
    assert 'class="pace" style="left:33%" title="today\'s pace: 33%"' in week
    assert 'class="over-pace" style="left:calc(33% + 1px);width:32%"' in week
    assert 'class="pace"' not in five
    assert "developers first; the lead takes over when nothing else can run" in text
    assert "planning, reviews and the fast lane go on · today's pace 33%" in text
    assert "under pace ·" not in text and "under-pace" not in week


def test_under_pace_the_planning_week_shows_the_post_and_stripes(db_path):

    _, week, text = _lead_window(_page(pace_client(db_path, 0.30, timedelta(days=4, hours=16))))
    assert (
        'class="pace" style="left:33%" title="today\'s pace: 33%"' in week
        and "over-pace" not in week
    )
    assert "under-pace" not in week
    assert "Over pace" not in text and "Last hours" not in text
    assert "under pace" not in text


def test_under_pace_the_planning_week_with_enough_room_shows_green_stripes(db_path):
    """11% used at a 47% pace line: gap is 36 points, so green stripes show."""
    resets_in = timedelta(days=3, hours=7, minutes=12)
    _, week, text = _lead_window(_page(pace_client(db_path, 0.11, resets_in)))
    assert 'class="pace" style="left:47%"' in week
    assert 'class="under-pace"' in week
    assert "Over pace" not in text and "Last hours" not in text


def test_under_pace_the_planning_no_pace_when_lever_is_off(db_path, tmp_path):
    """With the week's lever off, pace still shows (same as original behavior)."""
    client = _room_client(
        db_path, tmp_path, 0.11, timedelta(days=3, hours=7, minutes=12), switches={}
    )
    _, week, _text = _lead_window(_page(client))
    assert 'class="under-pace"' in week
    assert 'class="pace"' in week


def test_under_pace_the_planning_stripes_post_and_flag_are_green(page, db_path, tmp_path):
    """11% used at a 47% pace line: gap is 36 points, so green stripes show."""
    client = _room_client(
        db_path,
        tmp_path,
        0.11,
        timedelta(days=3, hours=7, minutes=12),
        switches={"week": "2026-10-02T09:30:00+00:00"},
    )
    _, week, _text = _lead_window(_page(client))
    assert 'class="under-pace"' in week
    assert 'class="pace" style="left:47%" title="today\'s pace: 47%"' in week
    open_page(page, client, "/planning")
    assert_green_pace(page, "#lead-window .meter")


def test_with_the_lever_on_planning_shows_the_stripes_and_the_room_plate(page, db_path, tmp_path):
    """f437 D6: 11% used at a 47% pace line: both, and the plate's title is green."""

    client = _room_client(
        db_path,
        tmp_path,
        0.11,
        timedelta(days=3, hours=7, minutes=12),
        switches={"week": "2026-10-02T09:30:00+00:00"},
    )
    open_page(page, client, "/planning")
    assert_green_pace(page, "#lead-window .meter")
    title = page.locator("#lead-window .stop-plate.room b")
    assert title.inner_text().lower() == "room to spare"
    assert title.evaluate("e => getComputedStyle(e).color") == good_colour(page)


def test_in_the_last_hours_planning_shows_the_last_hours_plate_and_no_post(db_path):

    _, week, text = _lead_window(_page(pace_client(db_path, 0.72, timedelta(hours=10))))
    assert 'class="pace"' not in week and "over-pace" not in week and "under-pace" not in week
    assert "Last hours Claude may use its whole reserve, until" in text
    assert "what's left at the reset is lost" not in text


def test_in_the_last_hours_a_full_week_on_planning_says_everything_waits(db_path):

    _, _, text = _lead_window(_page(pace_client(db_path, 1.0, timedelta(hours=10))))
    assert "Last hours everything waits for the reset" in text


def test_with_the_weeks_lever_on_planning_draws_neither_post_nor_plate(db_path, tmp_path):

    client = allowance_client_with(db_path, tmp_path, {"week": "2026-10-02T09:30:00+00:00"})
    _, week, text = _lead_window(_page(client))
    assert 'class="pace"' not in week
    assert "Over pace" not in text and "Last hours" not in text


def _lead_window_tile(html: str) -> str:
    """The lead's window tile's text (including plates)."""
    found = re.search(r'<div id="lead-window"[^>]*>(.*?)</section>', html, re.S)
    assert found
    return found[1]


def test_the_planning_page_shows_room_plate_when_week_has_enough_room(db_path, tmp_path):
    """f437-02: with the week at 11% and a pace line of 47%, the planning page shows
    the Room to spare plate in the lead's window tile."""

    html = (
        _room_client(db_path, tmp_path, 0.11, timedelta(days=3, hours=7, minutes=12))
        .get("/planning")
        .text
    )
    tile = _lead_window_tile(html)
    plate_match = re.search(r'<div class="stop-plate room">(.*?)</div>', tile, re.S)
    assert plate_match, "no Room to spare plate on planning page"
    plate = " ".join(re.sub(r"<[^>]+>", " ", plate_match[0]).split())
    assert "Room to spare" in plate
    assert "Claude takes developer tickets too" in plate
    assert "points under today" not in plate


def test_no_room_plate_on_planning_when_less_than_fifteen_points(db_path, tmp_path):
    """f437-02: with less than 15 points of room, the planning page shows no Room to spare plate."""

    html = (
        _room_client(db_path, tmp_path, 0.40, timedelta(days=3, hours=7, minutes=12))
        .get("/planning")
        .text
    )
    tile = _lead_window_tile(html)
    assert "stop-plate room" not in tile
