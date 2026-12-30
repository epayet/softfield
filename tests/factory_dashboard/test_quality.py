"""Tests for the faults reviews found per ticket: who counts, the groups, and the Agents page."""

import sqlite3
from pathlib import Path
from typing import Any

import pytest

from factory_dashboard import quality
from runner import metrics
from tests.factory_dashboard.conftest import LOCAL, OPUS, PROJECT, open_page
from tests.layout import PHONE, layout_problems

MINE = "tracked"


class Factory:
    """A database of its own, with one project, where a line merges a ticket or reviews."""

    def __init__(self, conn: sqlite3.Connection, project: str = MINE) -> None:
        self.conn = conn
        self.project = metrics.upsert_project(conn, project)
        self.run = metrics.upsert_run(conn, self.project, f"run-{project}")
        self.numbers: dict[str, int] = {}

    def _number(self, name: str) -> int:
        self.numbers[name] = self.numbers.get(name, 0) + 1
        return self.numbers[name]

    def card(self, key: str) -> int:
        return metrics.upsert_milestone(self.conn, self.project, key)

    def job(
        self, key: str, ticket: int | None, role: str, agent: str, outcome: str, at: str
    ) -> None:
        job = metrics.start_job(
            self.conn, self.run, ticket_id=ticket, milestone_id=self.card(key), role=role,
            agent=agent, attempt=self._number("job"), started=at,
        )  # fmt: skip
        metrics.finish_job(self.conn, job, ended=at, outcome=outcome)

    def merge(
        self, key: str, at: str, *faults: str, agent: str = LOCAL, lines: int = 100, **row: Any
    ) -> int:
        """A ticket of ``key`` merged ``at``, with a finding for each of ``faults``: a severity,
        with ``/verdict`` when the final review judged it."""
        name = f"{key}-{self._number(key):02}"
        fields: dict[str, Any] = {"difficulty": 3, "commit": "a" * 40, "largest_file": lines, **row}
        ticket = metrics.upsert_ticket(
            self.conn, self.project, name, milestone_id=self.card(key), merged_by=agent, **fields
        )
        self.job(key, ticket, "developer", agent, "passed", at)
        for fault in faults:
            severity, _, verdict = fault.partition("/")
            metrics.add_finding(
                self.conn, self.card(key), f"{key}-F{self._number('finding')}", ticket_id=ticket,
                severity=severity, verdict=verdict or None,
            )  # fmt: skip
        return ticket

    def review(self, key: str, at: str, outcome: str = "passed") -> None:
        self.job(key, None, "review", OPUS, outcome, at)


@pytest.fixture
def factory(tmp_path: Path) -> Factory:
    return Factory(metrics.open_db(tmp_path / "quality.sqlite"))


def test_a_ticket_counts_once_a_passed_review_read_it(factory):
    factory.merge("f1", "2026-12-01T10:00:00+00:00", "should-fix")
    assert quality.reviewed(factory.conn, [MINE]) == []
    factory.review("f1", "2026-12-01T11:00:00+00:00", "failed")
    assert quality.reviewed(factory.conn, [MINE]) == []
    # noon in Paris is eleven in UTC: the times are compared, not their text
    factory.review("f1", "2026-12-01T12:00:00+01:00")
    factory.merge("f1", "2026-12-01T11:30:00+00:00", "blocking")  # after the review
    [read] = quality.reviewed(factory.conn, [MINE])
    assert (read.agent, read.blocking, read.should_fix) == (LOCAL, 0, 1)


def test_nits_and_rejected_findings_are_no_faults(factory):
    factory.merge(
        "f1", "2026-12-01T10:00:00+00:00",
        "nit", "should-fix/rejected", "blocking/rejected", "should-fix/confirmed",
        "blocking/missed",
    )  # fmt: skip
    factory.merge("f1", "2026-12-01T10:30:00+00:00")
    factory.review("f1", "2026-12-02T10:00:00+00:00")
    found = quality.by_agent(quality.reviewed(factory.conn, [MINE]))
    assert (found[LOCAL].blocking, found[LOCAL].should_fix) == (1, 1)
    assert found[LOCAL].per_ticket == 1.0  # two faults over two tickets, one with none


def test_each_ticket_is_its_authors_and_its_projects(factory):
    factory.merge("f1", "2026-12-01T10:00:00+00:00", "should-fix", agent=LOCAL)
    stuck = factory.merge("f1", "2026-12-01T12:00:00+00:00", "blocking", agent=OPUS)
    factory.job("f1", stuck, "developer", LOCAL, "failed", "2026-12-01T11:00:00+00:00")
    factory.merge("f2", "2026-12-01T12:00:00+00:00", agent=OPUS)
    theirs = Factory(factory.conn, "elsewhere")
    theirs.merge("f1", "2026-12-01T10:00:00+00:00", "blocking", "blocking")
    for key in ("f1", "f2"):
        factory.review(key, "2026-12-02T10:00:00+00:00")
    theirs.review("f1", "2026-12-02T10:00:00+00:00")
    mine = quality.by_agent(quality.reviewed(factory.conn, [MINE]))
    assert list(mine) == [OPUS, LOCAL]  # the most tickets first
    assert (mine[LOCAL].tickets, mine[LOCAL].should_fix, mine[LOCAL].blocking) == (1, 1, 0)
    assert (mine[OPUS].tickets, mine[OPUS].per_ticket) == (2, 0.5)
    one = quality.by_agent(quality.reviewed(factory.conn, [MINE], "f2"))
    assert {a: q.tickets for a, q in one.items()} == {OPUS: 1}
    both = quality.by_agent(quality.reviewed(factory.conn, [MINE, "elsewhere"]))
    assert (both[LOCAL].tickets, both[LOCAL].per_ticket) == (2, 1.5)


@pytest.mark.usefixtures("paris")
def test_a_month_is_the_machines_own_and_a_size_has_its_band(factory):
    factory.merge("f1", "2026-11-30T23:30:00+00:00", "should-fix", lines=499)  # December in Paris
    factory.merge("f1", "2026-11-30T22:30:00+00:00", lines=500)
    factory.merge("f1", "2026-12-05T10:00:00+00:00", lines=3000)
    factory.merge("f1", "2026-12-05T10:00:00+00:00", lines=0)  # no code
    factory.review("f1", "2026-12-06T10:00:00+00:00")
    tickets = quality.reviewed(factory.conn, [MINE])
    monthly = quality.by(tickets, quality.month)[LOCAL]
    assert {m: (q.tickets, q.should_fix) for m, q in monthly.items()} == {
        "2026-11": (1, 0),
        "2026-12": (3, 1),
    }
    sizes = quality.by(tickets, quality.size)[LOCAL]
    assert {name: q.tickets for name, q in sizes.items()} == {
        "under 500 lines": 1,
        "500 to 1,500": 1,
        "over 3,000": 1,
    }


def test_the_corrected_difficulty_is_the_one_that_counts(factory):
    factory.merge("f1", "2026-12-01T10:00:00+00:00", difficulty=2, difficulty_corrected=5)
    factory.merge("f1", "2026-12-01T10:00:00+00:00", difficulty=4)
    factory.merge("f1", "2026-12-01T10:00:00+00:00", difficulty=None)
    factory.review("f1", "2026-12-02T10:00:00+00:00")
    assert quality.by_agent(quality.reviewed(factory.conn, [MINE]))[LOCAL].difficulty == 4.5


@pytest.fixture
def faults_client(db_path: Path, serve):
    """Six tickets of the local model over two months, with six faults, one of them blocking, and
    two of Opus's with none."""
    conn = metrics.open_db(db_path)
    factory = Factory(conn, PROJECT)
    for n in range(6):
        month = "11" if n < 2 else "12"
        fault = "should-fix" if n else "blocking"
        factory.merge("f90", f"2026-{month}-0{n + 1}T10:00:00+00:00", fault, lines=2000)
    for n in (1, 2):
        factory.merge("f90", f"2026-12-0{n}T10:00:00+00:00", agent=OPUS, lines=100)
    factory.review("f90", "2026-12-20T10:00:00+00:00")
    conn.close()
    return serve()


def test_the_page_draws_each_agents_faults_by_month_and_by_file(page, faults_client):
    open_page(page, faults_client, "/agents?milestone=f90")
    bay = page.locator("#faults")

    def cells(table: int) -> list[list[str]]:
        rows = bay.locator("table").nth(table).locator("tbody tr").all()
        return [[" ".join(c.split()) for c in r.locator("td").all_text_contents()] for r in rows]

    assert cells(0) == [[LOCAL, "1.0 6", "1", "3.0"], [OPUS, "0.0 2", "0", "3.0"]]
    assert cells(1) == [[LOCAL, "1.0 2", "1.0 4"], [OPUS, "–", "0.0 2"]]
    assert cells(2) == [[LOCAL, "–", "1.0 6"], [OPUS, "0.0 2", "–"]]
    months = bay.locator("table").nth(1).locator("th").all_text_contents()
    assert months == ["Agent", "Nov", "Dec"]
    fill = bay.locator("tbody .fill").first
    bar, track = fill.bounding_box(), fill.locator("..").bounding_box()
    assert bar["width"] == pytest.approx(track["width"] - 2, abs=1)  # the highest rate fills it
    faded = "e => Number(getComputedStyle(e).opacity)"
    first = bay.locator("table").first.locator(".fault-cell")
    assert first.nth(0).evaluate(faded) == 1
    assert first.nth(1).evaluate(faded) < 1  # under five tickets


def test_the_faults_fit_a_phone(page, faults_client):
    page.set_viewport_size(PHONE)
    open_page(page, faults_client, "/agents?milestone=f90")
    assert page.locator("#faults").is_visible()
    assert page.evaluate("() => document.documentElement.scrollWidth") <= PHONE["width"]
    assert layout_problems(page) == []


def test_a_card_with_no_reviewed_ticket_says_so(serve):
    html = serve(live=False).get("/agents?milestone=nothing").text
    assert "No reviewed tickets to show." in html
