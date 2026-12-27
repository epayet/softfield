"""Tests for ``factory_dashboard.reports_page``: the lead's read (f59-02), each tile's line
(f59-08), the graphs' numbers (F59 D19) and Where your time went (f86-02)."""

from datetime import date, timedelta

from factory_dashboard.reports import PLANTING, CardTime, OwnerTime, Week
from factory_dashboard.reports_page import charts, read_blocks, tile_lines, time_rows
from tests.factory_dashboard.test_reports import FACTORY, READ, TRAVEL

# --- the lead's read (f59-02, F59 D5, D7) -------------------------------------------------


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


# --- each tile's line over the weeks (f59-08, F59 D12) -----------------------------------


def test_a_number_below_zero_draws_below_the_zero_line():
    weeks = [Week(date(2026, 10, 5) + timedelta(7 * n), savings=s) for n, s in enumerate((-10, 10))]
    line = tile_lines(weeks, weeks[1])["savings"]
    assert line.zero == 15
    assert [p.split(",")[1] for p in line.runs[0].split()] == ["26.0", "4.0"]


# --- the graphs' numbers (F59 D19) --------------------------------------------------------


def test_claudes_dollars_split_by_kind_of_job():
    dollars = {"planner": 4.0, "lead-ticket": 3.0, "review": 2.0, "checkpoint": 1.0, "report": 0.5}
    shown = Week(date(2026, 10, 19), dollars=dollars)
    found = charts([shown], shown)["report-dollars"]
    kinds = [found[kind] for kind in ("planning", "lead", "review", "other", "total")]
    assert kinds == [[4.0], [3.0], [2.0], [1.5], [10.5]]


# --- the owner's time on the page (f86-02, F86 D6) ---------------------------------------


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
