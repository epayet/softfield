"""Tests for the runs list and run detail pages (f1-14, f1-40)."""

import re
import sqlite3
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from runner import metrics
from runner.metrics import open_db
from tests.factory_dashboard.conftest import (
    LOCAL,
    NOW,
    OPUS,
    OTHER,
    PROJECT,
    _at,
    open_page,
    write_fixture,
)


def section(html: str, name: str) -> str:
    """The text of the page's ``<section id="name">``, tags stripped."""
    match = re.search(rf'<section[^>]*\bid="{name}"[^>]*>(.*?)</section>', html, re.S)
    assert match, f"no section {name}"
    return " ".join(re.sub(r"<[^>]+>", " ", match.group(1)).split())


def section_raw(html: str, name: str) -> str:
    """The raw HTML of the page's ``<section id="name">``."""
    match = re.search(rf'<section[^>]*\bid="{name}"[^>]*>(.*?)</section>', html, re.S)
    assert match, f"no section {name}"
    return match.group(1)


def write_runs(conn: sqlite3.Connection) -> None:
    """Runs for the runs page tests: a running run, a completed run, and a stopped run."""
    project = metrics.upsert_project(conn, PROJECT)
    f1 = metrics.upsert_milestone(conn, project, "f1")

    # Running run (fresh heartbeat)
    running_run = metrics.upsert_run(
        conn,
        project,
        "20261002-113500",
        command="milestone f1",
        started=_at(timedelta(minutes=25)),
        heartbeat=_at(timedelta(seconds=30)),
    )
    live = metrics.upsert_ticket(
        conn,
        project,
        "f1-04-live",
        milestone_id=f1,
        kind="developer",
        state="running",
        difficulty=5,
    )
    metrics.start_job(
        conn,
        running_run,
        ticket_id=live,
        milestone_id=f1,
        role="developer",
        agent=LOCAL,
        attempt=2,
        started=_at(timedelta(minutes=12)),
    )

    # Completed run
    completed_run = metrics.upsert_run(
        conn,
        project,
        "20260930-100000",
        command="milestone f1",
        started="2026-09-30T10:00:00+02:00",
        ended=_at(timedelta(hours=1)),
        verdict="3 merged, 0 not",
    )
    for tid, role in [
        ("f1-01-first", "developer"),
        ("f1-02-escalated", "direction"),
        ("f1-03-lead", "lead-ticket"),
    ]:
        t = metrics.upsert_ticket(
            conn, project, tid, milestone_id=f1, kind="developer", state="done", difficulty=4
        )
        metrics.start_job(
            conn,
            completed_run,
            ticket_id=t,
            milestone_id=f1,
            role=role,
            agent=OPUS,
            attempt=1,
            started="2026-09-30T10:00:00+02:00",
        )

    # Stopped run (old heartbeat)
    metrics.upsert_run(
        conn,
        project,
        "20260920-100000",
        command="backfill",
        heartbeat=_at(timedelta(minutes=3)),
    )


@pytest.fixture
def runs_client(db_path: Path) -> TestClient:
    """A client over the fixture plus ``write_runs``'s rows."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = open_db(db_path)
    try:
        write_fixture(conn)
        write_runs(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


@pytest.fixture
def stopped_client(db_path: Path) -> TestClient:
    """A client with a run whose heartbeat is 3 min old (shows "stopped")."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = open_db(db_path)
    try:
        write_fixture(conn)
        # Stopped run with old heartbeat
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_run(
            conn,
            project,
            "20260920-stopped",
            command="backfill",
            heartbeat=(NOW - timedelta(minutes=3)).isoformat(),
        )
        write_runs(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def body_rows(html: str) -> list[str]:
    """The table's rows, without its header row."""
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    return [r for r in rows if "<td" in r and "<th" not in r]


def cells(row: str) -> list[str]:
    """A row's cells, tags stripped."""
    found = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
    return [" ".join(re.sub(r"<[^>]+>", " ", td).split()) for td in found]


def test_runs_list_shows_newest_first_with_verdicts(runs_client):
    rows = body_rows(runs_client.get("/runs?all=1").text)
    # First row: running run (newest), its pill and no minutes
    assert "/runs/20261002-113500?" in rows[0]
    assert cells(rows[0])[2] == "running"
    assert 'class="pill running"' in rows[0]
    assert cells(rows[0])[4] == "–"
    # Second row: completed run, its verdict and no pill
    assert "/runs/20260930-100000?" in rows[1]
    assert cells(rows[1])[2] == "3 merged, 0 not"
    assert "pill" not in rows[1]
    # Third row: stopped run
    assert "/runs/20260920-100000?" in rows[2]
    assert cells(rows[2])[2] == "stopped"
    assert 'class="pill critical"' in rows[2]
    assert cells(rows[2])[4] == "–"


def test_the_columns_are_the_start_the_command_how_it_went_jobs_and_minutes(
    multi_project_runs_client,
):
    html = multi_project_runs_client.get("/runs").text
    heads = [h.strip() for h in re.findall(r"<th\b[^>]*>(.*?)</th>", html, re.S)]
    assert heads == ["Started", "Project", "Command", "How it went", "Jobs", "Minutes"]
    link = re.search(r'<a href="/runs/20260930-100000\?project=coucou">(.*?)</a>', html)
    assert link and re.fullmatch(r"30 Sep \d\d:00", link.group(1))


def test_the_plate_is_the_one_heading_and_counts_the_runs_with_a_job(runs_client):
    for path in ("/runs", "/runs?all=1"):
        html = runs_client.get(path).text
        headings = re.findall(r"<h1[^>]*>(.*?)</h1>", html, re.S)
        assert headings == ["Runs"], path
        plate = re.search(r'<div class="page-plate">(.*?)</h1>(.*?)</div>\s*</div>', html, re.S)
        assert plate, path
        with_job = sum(1 for row in body_rows(html) if cells(row)[3] != "0")
        assert f"<b>{with_job}</b><span>runs with work</span>" in html, path
        assert "<h2>Runs" not in html, path


def test_a_run_with_no_job_is_left_out_and_counted(db_path, runs_client):
    conn = open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_run(conn, project, "20260919-100000", command="run", ended=_at(timedelta(1)))
    finally:
        conn.close()
    html = runs_client.get("/runs").text
    assert all(cells(row)[3] != "0" for row in body_rows(html))
    assert "20260919-100000" not in html
    everything = runs_client.get("/runs?all=1").text
    left_out = len(body_rows(everything)) - len(body_rows(html))
    assert left_out >= 1
    line = re.search(r'<p class="sub left-out">(.*?)</p>', html, re.S)
    assert line, "no line under the table"
    assert f"{left_out} " in line.group(1)
    assert 'href="/runs?project=coucou&amp;all=1"' in line.group(1)
    assert html.index("</table>") < line.start()
    assert "20260919-100000" in everything
    assert "left-out" not in everything


def test_a_live_run_with_no_job_is_left_out_too(db_path, runs_client):
    conn = open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_run(
            conn,
            project,
            "20261002-115900",
            command="run",
            started=_at(timedelta(minutes=1)),
            heartbeat=_at(timedelta(seconds=10)),
        )
    finally:
        conn.close()
    assert "20261002-115900" not in runs_client.get("/runs").text
    assert "20261002-115900" in runs_client.get("/runs?all=1").text


def test_with_no_run_left_out_there_is_no_line(tmp_path):
    from factory_dashboard.app import create_app

    own_db = tmp_path / "one-run.sqlite"
    conn = open_db(own_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        run = metrics.upsert_run(conn, project, "20261001-090000", started=_at(timedelta(hours=2)))
        metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=None,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started=_at(timedelta(hours=2)),
        )
    finally:
        conn.close()
    html = TestClient(create_app(own_db, PROJECT), base_url="http://127.0.0.1:8765").get("/runs")
    assert len(body_rows(html.text)) == 1
    assert "left-out" not in html.text


def test_the_page_plate_takes_any_name_numbers_and_note():
    from factory_dashboard.web import templates

    html = templates.env.from_string(
        '{% from "_partials/page_plate.html" import page_plate %}'
        '{{ page_plate("The queue", [("124", "tickets"), ("87", "can go")], "a <note>") }}'
    ).render()
    assert "<h1>The queue</h1>" in html
    assert "<b>124</b><span>tickets</span>" in html
    assert "<b>87</b><span>can go</span>" in html
    assert "a &lt;note&gt;" in html


def test_on_a_phone_the_plate_is_low_and_the_page_keeps_its_width(page, multi_project_runs_client):
    page.set_viewport_size({"width": 390, "height": 844})
    open_page(page, multi_project_runs_client, "/runs")
    plate = page.locator(".page-plate")
    plate.wait_for(state="visible", timeout=5000)
    assert plate.bounding_box()["height"] <= 72
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


def test_run_page_shows_jobs_and_tickets(runs_client):
    html = runs_client.get("/runs/20261002-113500").text
    info = section(html, "info")
    assert "milestone f1" in info
    assert "running" in info
    assert "stopped" not in info

    jobs_raw = section_raw(html, "jobs")
    job_links = re.findall(r'href="/jobs/(\d+)', jobs_raw)
    assert len(job_links) == 1

    tickets = section(html, "tickets")
    assert "f1-04-live" in tickets
    tickets_raw = section_raw(html, "tickets")
    ticket_links = re.findall(r'href="/tickets/([^"?]+)', tickets_raw)
    assert "f1-04-live" in ticket_links


def test_unknown_run_is_404(runs_client):
    resp = runs_client.get("/runs/f999-unknown")
    assert resp.status_code == 404


def test_a_run_with_fresh_heartbeat_shows_running(runs_client):
    html = runs_client.get("/runs/20261002-113500").text
    info = section(html, "info")
    assert "running" in info
    assert "stopped" not in info


def test_a_run_with_3_min_old_heartbeat_shows_stopped(stopped_client):
    html = stopped_client.get("/runs/20260920-stopped").text
    info = section(html, "info")
    assert "stopped" in info
    assert "running" not in info


def test_runs_list_checks_every_row(runs_client):
    rows = body_rows(runs_client.get("/runs?all=1").text)
    assert len(rows) >= 3
    # Every row links to its run, and has its minutes (or a dash) and how it went
    for i, row in enumerate(rows):
        assert re.search(r'href="/runs/2026\d{4}-\d{6}\?project=', row), f"row {i} has no link"
        _, _, how, _, minutes = cells(row)
        assert how, f"row {i} missing how it went"
        assert minutes == "–" or float(minutes) >= 0, f"row {i} missing minutes or dash"


@pytest.fixture
def multi_project_runs_client(db_path: Path):
    """A client with runs in two projects."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = open_db(db_path)
    try:
        write_fixture(conn)
        write_runs(conn)
        other_project = metrics.upsert_project(conn, OTHER)
        metrics.upsert_run(
            conn,
            other_project,
            "20261003-100000",
            command="milestone m1",
            started=(NOW - timedelta(hours=2)).isoformat(),
            ended=(NOW - timedelta(hours=1)).isoformat(),
            verdict="merged",
        )
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_runs_shows_every_project(multi_project_runs_client):
    html = multi_project_runs_client.get("/runs?all=1").text
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    tbody_rows = [r for r in rows if "<td" in r and "<th" not in r]
    projects_in_rows: dict[str, bool] = {}
    proj_count = 0
    for row in tbody_rows:
        td_match = re.search(r'<td class="proj">(.*?)</td>', row, re.S)
        assert td_match, f"no Project cell in row with {row[:80]}"
        proj_count += 1
        cell_text = re.sub(r"<[^>]+>", " ", td_match.group(1)).strip()
        projects_in_rows[cell_text] = True
    assert proj_count > 0, "no Project cells found"
    assert "coucou" in projects_in_rows
    assert "other" in projects_in_rows


def test_run_page_opens_for_any_project(multi_project_runs_client):
    html = multi_project_runs_client.get("/runs/20261003-100000").text
    info = section(html, "info")
    assert "merged" in info


def test_two_projects_runs_of_one_name_each_open_their_own(db_path, multi_project_runs_client):
    name = "20261002-113500"  # coucou's running run has this name too
    conn = open_db(db_path)
    try:
        other = metrics.upsert_project(conn, OTHER)
        run = metrics.upsert_run(
            conn, other, name, command="milestone m9", started=_at(timedelta(minutes=20))
        )
        metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=None,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started=_at(timedelta(minutes=20)),
        )
    finally:
        conn.close()
    listed = multi_project_runs_client.get("/runs").text
    links = re.findall(rf'href="(/runs/{name}\?project=[^"]+)"', listed)
    assert sorted(links) == [f"/runs/{name}?project={p}" for p in (PROJECT, OTHER)]
    for project, command, not_it in ((PROJECT, "f1", "m9"), (OTHER, "m9", "f1")):
        info = section(
            multi_project_runs_client.get(f"/runs/{name}?project={project}").text, "info"
        )
        assert f"milestone {command}" in info
        assert f"milestone {not_it}" not in info
    # no project is the page's own; one with no run of this name still opens one
    assert "milestone f1" in section(multi_project_runs_client.get(f"/runs/{name}").text, "info")
    assert multi_project_runs_client.get(f"/runs/{name}?project=nobody").status_code == 200
    elsewhere = multi_project_runs_client.get(f"/runs/20261003-100000?project={PROJECT}")
    assert "milestone m1" in section(elsewhere.text, "info")


@pytest.fixture
def single_project_runs_client(db_path: Path) -> TestClient:
    """A client with only the coucou project (no Project column on Runs)."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = open_db(db_path)
    try:
        write_fixture(conn)
        write_runs(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_with_one_project_runs_has_no_project_column(single_project_runs_client):
    html = single_project_runs_client.get("/runs").text
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    thead = [r for r in rows if "<th" in r]
    assert not any("Project" in r for r in thead), "single project should not show Project column"
    tbody = [r for r in rows if "<td" in r and "<th" not in r]
    header_cells = len(re.findall(r"<th[^>]*>", thead[0]))
    for row in tbody:
        td_count = len(re.findall(r"<td[^>]*>", row))
        assert td_count == header_cells, f"row has {td_count} cells, header has {header_cells}"
        for td in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S):
            text = re.sub(r"<[^>]+>", " ", td).strip()
            assert text != PROJECT, f"row cell holds project name: {text}"
