import re
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from factory_dashboard import bench
from runner import metrics
from tests.factory_dashboard.conftest import LOCAL, NOW, OTHER_LOCAL, PROJECT


def text(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def rows(html: str) -> list[list[str]]:
    """Each body row of the grid: its cells' text. Columns: ticket, difficulty, then the
    agents in alphabetical order (``OTHER_LOCAL``, ``LOCAL``)."""
    body = re.search(r"<tbody>(.*?)</tbody>", html, re.S)
    assert body
    return [
        [text(cell) for cell in re.findall(r"<td.*?</td>", tr, re.S)]
        for tr in re.findall(r"<tr>.*?</tr>", body.group(1), re.S)
    ]


def write_bench(conn: sqlite3.Connection) -> None:
    """On top of ``write_fixture``, bench jobs on ``f1-01-first`` (d4) and ``f1-02-escalated``
    (d5), by ``LOCAL`` and ``OTHER_LOCAL``:
    - f1-01 by LOCAL: failed, then passed (attempt 2), 20 min, 300k tokens;
    - f1-01 by OTHER_LOCAL: refused;
    - f1-02 by LOCAL: failed, then would escalate;
    - f1-02 by OTHER_LOCAL: not benched (an empty cell)."""
    project = metrics.upsert_project(conn, PROJECT)
    f1 = metrics.upsert_milestone(conn, project, "f1")
    run = metrics.upsert_run(conn, project, "bench-20261001-100000", command="bench")
    first = metrics.upsert_ticket(conn, project, "f1-01-first", milestone_id=f1)
    escalated = metrics.upsert_ticket(conn, project, "f1-02-escalated", milestone_id=f1)
    for ticket, agent, n, outcome, note in (
        (first, LOCAL, 1, "failed", None),
        (first, LOCAL, 2, "passed", None),
        (first, OTHER_LOCAL, 3, "refused", "it resets Fri 3 Oct 10:00"),
        (escalated, LOCAL, 4, "failed", None),
        (escalated, LOCAL, 5, "failed", "would escalate"),
    ):
        job = metrics.start_job(
            conn,
            run,
            ticket_id=ticket,
            milestone_id=f1,
            role="bench",
            agent=agent,
            attempt=n,
            started="2026-10-01T10:00:00+02:00",
        )
        metrics.finish_job(
            conn,
            job,
            ended="2026-10-01T10:10:00+02:00",
            outcome=outcome,
            note=note,
            tokens_in=100_000,
            tokens_out=50_000,
        )


@pytest.fixture
def bench_client(db_path: Path) -> TestClient:
    """A client over the fixture plus ``write_bench``'s rows."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = metrics.open_db(db_path)
    try:
        write_bench(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_two_tickets_by_two_agents_make_a_two_by_two_grid(bench_client):
    html = bench_client.get("/bench").text
    head = re.search(r"<thead>(.*?)</thead>", html, re.S)
    assert head
    assert text(head.group(1)) == f"Ticket Difficulty {OTHER_LOCAL} {LOCAL}"
    first, escalated = rows(html)
    assert first[:2] == ["f1-01-first", "4"]
    assert first[2] == "refused 10.0 min · 150k tokens"
    assert first[3] == "passed at attempt 2 20.0 min · 300k tokens"
    assert escalated[:2] == ["f1-02-escalated", "5"]
    assert escalated[3].startswith("would escalate")
    assert 'href="/tickets/f1-01-first?project=coucou"' in html


def test_a_pair_never_benched_is_an_empty_cell(bench_client):
    first, escalated = rows(bench_client.get("/bench").text)
    assert escalated[2] == ""
    assert first[2] != ""


def test_a_cell_links_to_the_last_bench_job(bench_client):
    html = bench_client.get("/bench").text
    assert re.search(r'href="/jobs/\d+\?project=coucou"[^>]*>\s*<span[^>]*>passed at', html)


def test_without_bench_jobs_the_page_says_so_with_no_terminal_command(client):
    html = client.get("/bench").text
    assert "Nothing benched yet." in html
    assert "softfield bench" not in html
    assert "<tbody>" not in html
    assert not hasattr(bench, "COMMAND")


BENCH_LINK = r'<a href="/bench\?project=coucou">Bench: finished tickets replayed</a>'


def test_agents_links_to_the_bench_at_its_foot(bench_client):
    html = bench_client.get("/agents").text
    page = re.search(r'<div class="page agents-page">(.*)</main>', html, re.S)
    assert page
    assert re.search(BENCH_LINK + r"</p>\s*</div>\s*$", page[1])


def test_agents_has_no_bench_link_when_the_project_has_no_bench(client):
    html = client.get("/agents").text
    assert not re.search(BENCH_LINK, html)


def test_bench_lights_agents_and_has_a_way_back(bench_client):
    html = bench_client.get("/bench").text
    assert re.search(r'href="/agents\?project=coucou"[^>]*aria-current="page"', html)
    crumbs = re.search(r'<nav class="crumbs"[^>]*>(.*?)</nav>', html, re.S)
    assert crumbs and 'href="/agents?project=coucou"' in crumbs[1]
    # choosing another project stays on the Bench
    assert re.search(r'<form class="filters"[^>]*action="/bench"', html)
