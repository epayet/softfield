"""Tests for the jobs page (f1-08) and the job detail page (f1-09)."""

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
    OTHER_LOCAL,
    PROJECT,
    _at,
)


def section(html: str, name: str) -> str:
    """The text of the page's section by id or class, tags stripped."""
    match = re.search(rf'<section[^>]*\bid="{name}"[^>]*>(.*?)</section>', html, re.S)
    if match:
        return " ".join(re.sub(r"<[^>]+>", " ", match.group(1)).split())
    match = re.search(
        rf'<section[^>]*class="[^"]*\b{name}\b[^"]*"[^>]*>(.*?)</section>', html, re.S
    )
    assert match, f"no section {name}"
    return " ".join(re.sub(r"<[^>]+>", " ", match.group(1)).split())


def write_jobs(conn: sqlite3.Connection) -> int:
    """Jobs with gates, for the jobs page. Not in write_fixture so the overview tests stay
    pinned. Returns the id of the one job with a failed check."""
    project = metrics.upsert_project(conn, PROJECT)
    f1 = metrics.upsert_milestone(conn, project, "f1")
    f1_run = metrics.upsert_run(conn, project, "20260930-100000")
    m4 = metrics.upsert_milestone(conn, project, "m4")
    m4_run = metrics.upsert_run(conn, project, "20260920-100000")

    # A job that passed with gates (all ok)
    t = metrics.upsert_ticket(conn, project, "f1-01-first", milestone_id=f1)
    job = metrics.start_job(
        conn,
        f1_run,
        ticket_id=t,
        milestone_id=f1,
        role="developer",
        agent=LOCAL,
        attempt=1,
        started="2026-09-30T10:00:00+02:00",
    )
    metrics.finish_job(
        conn,
        job,
        ended="2026-09-30T10:10:00+02:00",
        outcome="passed",
        tokens_in=200_000,
        tokens_out=10_000,
        gates=[
            {"name": "lint", "ok": True, "seconds": 2.0, "log": "ok"},
            {"name": "tests", "ok": True, "seconds": 30.0, "log": "ok"},
        ],
    )

    # A job that failed at a gate (the only one with a failed check)
    escalated = metrics.upsert_ticket(conn, project, "f1-02-escalated", milestone_id=f1)
    job = metrics.start_job(
        conn,
        f1_run,
        ticket_id=escalated,
        milestone_id=f1,
        role="direction",
        agent=OPUS,
        attempt=1,
        started="2026-09-30T10:05:00+02:00",
    )
    failed_job_id = job
    metrics.finish_job(
        conn,
        job,
        ended="2026-09-30T10:12:00+02:00",
        outcome="failed",
        tokens_in=200_000,
        tokens_out=10_000,
        cost_usd=1.0,
        peak_context=166_000,
        context_limit=184_000,
        tokens_cached=50_000,
        steps=100,
        requests=50,
        refused_commands=3,
        note="Escalation note",
        gates=[
            {"name": "lint", "ok": True, "seconds": 2.0, "log": "lint log"},
            {"name": "tests", "ok": False, "seconds": 30.0, "log": "FAIL"},
            {"name": "format", "ok": False, "seconds": 0.4, "log": "format log"},
            {"name": "mypy", "ok": True, "seconds": 1.5, "log": "ok"},
            {"name": "ruff", "ok": True, "seconds": 0.8, "log": "ok"},
        ],
    )

    # A running job (no gates)
    live = metrics.upsert_ticket(conn, project, "f1-04-live", milestone_id=f1)
    metrics.start_job(
        conn,
        f1_run,
        ticket_id=live,
        milestone_id=f1,
        role="developer",
        agent=LOCAL,
        attempt=2,
        started=_at(timedelta(minutes=12)),
    )

    # Old m4 job with gates
    old = metrics.upsert_ticket(conn, project, "m4-01-old", milestone_id=m4)
    job = metrics.start_job(
        conn,
        m4_run,
        ticket_id=old,
        milestone_id=m4,
        role="developer",
        agent=LOCAL,
        attempt=1,
        started="2026-09-20T09:00:00+02:00",
    )
    metrics.finish_job(
        conn,
        job,
        ended="2026-09-20T09:05:00+02:00",
        outcome="passed",
        tokens_in=50_000,
        tokens_out=0,
        gates=[{"name": "lint", "ok": True, "seconds": 1.0, "log": "ok"}],
    )

    # A Claude escalation job with note
    esc = metrics.upsert_ticket(conn, project, "f1-02-escalated", milestone_id=f1)
    esc_job = metrics.start_job(
        conn,
        f1_run,
        ticket_id=esc,
        milestone_id=f1,
        role="escalation",
        agent=OPUS,
        attempt=1,
        started="2026-09-30T10:15:00+02:00",
    )
    metrics.finish_job(
        conn,
        esc_job,
        ended="2026-09-30T10:20:00+02:00",
        outcome="passed",
        cost_usd=1.0,
        note="Escalation note",
        tokens_in=10_000,
        tokens_cached=100_000,
        tokens_out=2_000,
    )

    return failed_job_id


@pytest.fixture
def client_with_jobs(db_path: Path):
    """A client over the fixture plus jobs with gates.
    Returns (client, failed_job_id, escalation_job_id)."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from runner.metrics import open_db

    conn = open_db(db_path)
    try:
        failed_id = write_jobs(conn)
        # The escalation job is the one with role="escalation" and outcome="passed"
        esc_row = conn.execute(
            "SELECT id FROM jobs WHERE role = 'escalation' AND outcome = 'passed' LIMIT 1"
        ).fetchone()
        esc_id = esc_row["id"] if esc_row else 0
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    return client, failed_id, esc_id


def test_no_filter_shows_all_jobs_newest_first(client_with_jobs):
    client, _, _ = client_with_jobs
    html = client.get("/jobs").text
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    tbody_rows = [r for r in rows if 'href="/jobs/' in r]
    assert len(tbody_rows) == 12
    expected_order = [12, 6, 4, 11, 9, 8, 7, 5, 3, 2, 1, 10]
    for i, job_id in enumerate(expected_order):
        row = tbody_rows[i]
        link_match = re.search(r'href="/jobs/(\d+)[?&]', row)
        assert link_match, f"row {i} has no job link"
        assert int(link_match.group(1)) == job_id


def test_filter_by_agent_and_role_shows_only_matching(client_with_jobs):
    client, _, _ = client_with_jobs
    resp = client.get("/jobs?agent=claude-opus&role=escalation")
    html = resp.text
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    tbody_rows = [r for r in rows if "<td" in r]
    assert len(tbody_rows) == 1
    row = tbody_rows[0]
    assert "escalation" in row
    assert "claude-opus" in row
    assert "/jobs/6" in row
    for job_id in (1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12):
        assert f"/jobs/{job_id}" not in row


def test_unknown_filter_value_shows_no_jobs_and_keeps_form(client_with_jobs):
    client, _, _ = client_with_jobs
    resp = client.get("/jobs?agent=nonexistent-agent&role=nonexistent-role")
    html = resp.text
    jobs_section = section(html, "jobs")
    assert "No jobs match" in jobs_section
    # The form keeps the values
    assert "nonexistent-agent" in html
    assert "nonexistent-role" in html


def test_failed_attempt_shows_failed_gate_name(client_with_jobs):
    """The row of the job with a failed check reads "failed" in the red pill with "tests"
    after it, and every other row's outcome is its pill alone."""
    client, failed_id, _ = client_with_jobs
    html = client.get("/jobs").text
    more_than_a_pill: dict[int, str] = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        link = re.search(r'href="/jobs/(\d+)[?&]', row)
        if not link:
            continue
        # Outcome is the cell before Minutes
        outcome = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)[-2].strip()
        if not re.fullmatch(r'<span class="pill[^"]*">[^<]*</span>', outcome):
            more_than_a_pill[int(link.group(1))] = outcome
    assert more_than_a_pill == {
        failed_id: '<span class="pill critical">failed</span> <span class="sub">tests</span>'
    }


def test_running_job_shows_running_outcome(client_with_jobs):
    client, _, _ = client_with_jobs
    html = client.get("/jobs").text
    jobs_section = section(html, "jobs")
    assert "running" in jobs_section


def write_more_jobs(conn: sqlite3.Connection, count: int) -> int:
    """Add ``count`` more finished jobs for the overflow test. Returns the last job id."""
    project = metrics.upsert_project(conn, PROJECT)
    f1 = metrics.upsert_milestone(conn, project, "f1")
    run = metrics.upsert_run(conn, project, "20260930-100000")
    conn.execute("BEGIN IMMEDIATE")
    try:
        last = 0
        for i in range(count):
            ticket = metrics.upsert_ticket(
                conn,
                project,
                f"f1-overflow-{i:04d}",
                milestone_id=f1,
                kind="developer",
                state="done",
                difficulty=3,
            )
            job = metrics.start_job(
                conn,
                run,
                ticket_id=ticket,
                milestone_id=f1,
                role="developer",
                agent=LOCAL,
                attempt=1,
                started="2026-09-30T11:00:00+02:00",
            )
            metrics.finish_job(
                conn,
                job,
                ended="2026-09-30T11:01:00+02:00",
                outcome="passed",
                tokens_in=10_000,
                tokens_out=1_000,
            )
            last = job
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return last


@pytest.fixture
def client_with_overflow(db_path: Path) -> TestClient:
    """A client over the fixture plus 205 extra jobs."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = open_db(db_path)
    try:
        write_jobs(conn)
        write_more_jobs(conn, 205)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_more_than_200_jobs_shows_200_and_count(client_with_overflow):
    html = client_with_overflow.get("/jobs").text
    assert "the 200 latest of 217" in html
    assert len(re.findall(r'<td class="time"><a href="/jobs/', html)) == 200


def test_a_job_names_its_card_by_its_short_key_and_links_to_the_whole_one(
    client_with_jobs, db_path
):
    client, _, _ = client_with_jobs
    key = "f314-if-copilot-has-pacing-logic-it"
    conn = open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        card = metrics.upsert_milestone(conn, project, key)
        run = metrics.upsert_run(conn, project, "20260930-100000")
        job = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=card,
            role="review",
            agent=LOCAL,
            attempt=1,
            started="2026-09-30T10:40:00+02:00",
        )
    finally:
        conn.close()
    html = client.get(f"/jobs/{job}").text
    assert f'<a href="/milestones/{key}?project={PROJECT}">F314</a>' in html


def write_review_job(conn: sqlite3.Connection) -> int:
    """A review job with findings, for the job detail page tests."""
    project = metrics.upsert_project(conn, PROJECT)
    f1 = metrics.upsert_milestone(conn, project, "f1")
    f1_run = metrics.upsert_run(conn, project, "20260930-110000")

    review = metrics.start_job(
        conn,
        f1_run,
        ticket_id=None,
        milestone_id=f1,
        role="review",
        agent=OPUS,
        attempt=1,
        started="2026-09-30T11:00:00+02:00",
    )
    metrics.finish_job(
        conn,
        review,
        ended="2026-09-30T11:15:00+02:00",
        outcome="passed",
        cost_usd=1.50,
        tokens_in=10_000,
        tokens_cached=100_000,
        tokens_out=2_000,
    )
    metrics.add_finding(
        conn, f1, "RV-1", job_id=review, severity="blocking", summary="Missing input validation"
    )
    metrics.add_finding(
        conn,
        f1,
        "RV-2",
        job_id=review,
        severity="should-fix",
        summary="Edge case in error handling",
    )
    return review


@pytest.fixture
def client_with_review(db_path: Path):
    """A client over the fixture plus a review job with findings.
    Returns (client, review_job_id)."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = open_db(db_path)
    try:
        review_id = write_review_job(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    return client, review_id


def test_failed_attempt_shows_gates_and_peak_context(client_with_jobs):
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    gates = section(html, "job-checks")
    assert "lint" in gates
    assert "tests" in gates
    assert "pass" in gates
    assert "fail" in gates
    context = section(html, "job-main")
    assert "166k of 184k" in context


def test_claude_escalation_shows_dollars_and_note(client_with_jobs):
    client, _, esc_id = client_with_jobs
    html = client.get(f"/jobs/{esc_id}").text
    main_section = section(html, "job-main")
    assert "$1.00" in main_section
    note_section = section(html, "job-note")
    assert "Escalation note" in note_section


def test_review_job_lists_findings_with_severity(client_with_review):
    client, review_id = client_with_review
    html = client.get(f"/jobs/{review_id}").text
    findings = section(html, "findings")
    assert "RV-1" in findings
    assert "RV-2" in findings
    assert "blocking" in findings
    assert "should-fix" in findings


def test_unknown_job_id_returns_404(client_with_jobs):
    client, _, _ = client_with_jobs
    resp = client.get("/jobs/999999")
    assert resp.status_code == 404


@pytest.fixture
def client_with_backfilled_job(db_path: Path):
    """A client over the fixture plus a job as ``runner backfill`` writes one: its gates'
    seconds weren't kept (f1-F1). Returns (client, job_id)."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from runner import metrics

    conn = open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        run = metrics.upsert_run(
            conn,
            project,
            "20260801-100000",
            command="backfill",
            started="2026-08-01T10:00:00+02:00",
        )
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=None,
            role="developer",
            agent="local-qwen3.6-35b-a3b",
            attempt=1,
            started="2026-08-01T10:00:00+02:00",
            log_path=".softfield/var/runs/20260801-100000/m4-01-old/opencode-1.jsonl",
        )
        log = ".softfield/var/runs/20260801-100000/m4-01-old/gates-1.txt"
        metrics.finish_job(
            conn,
            job_id,
            ended="2026-08-01T10:20:00+02:00",
            outcome="failed",
            tokens_in=200_000,
            tokens_out=12_000,
            gates=[
                {"name": "ruff", "ok": True, "seconds": None, "log": log},
                {"name": "tests", "ok": False, "seconds": None, "log": log},
            ],
        )
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765"), job_id


def test_backfilled_job_shows_its_gates_without_seconds(client_with_backfilled_job):
    client, job_id = client_with_backfilled_job
    resp = client.get(f"/jobs/{job_id}")
    assert resp.status_code == 200
    checks = section(resp.text, "job-checks")
    assert "ruff pass" in checks
    assert "tests fail" in checks
    assert "None" not in checks


def test_job_log_path_is_shown_not_linked(client_with_backfilled_job):
    """The dashboard serves no logs, so the path is text, not a dead link."""
    client, job_id = client_with_backfilled_job
    html = client.get(f"/jobs/{job_id}").text
    assert ".softfield/var/runs/20260801-100000/m4-01-old/opencode-1.jsonl" in section(
        html, "job-session"
    )
    assert "/static/logs/" not in html


def test_job_page_shows_the_gz_path_when_only_the_compressed_log_exists(
    client_with_backfilled_job, db_path, tmp_path
):
    """ADR 39 item 3 (F325): the path that exists now."""
    client, job_id = client_with_backfilled_job
    rel = ".softfield/var/runs/20260801-100000/m4-01-old/opencode-1.jsonl"
    conn = open_db(db_path)
    try:
        conn.execute("UPDATE projects SET repo = ? WHERE name = ?", (str(tmp_path), PROJECT))
        conn.commit()
    finally:
        conn.close()
    log = tmp_path / rel
    log.parent.mkdir(parents=True)
    log.write_text("{}\n")
    assert rel + ".gz" not in client.get(f"/jobs/{job_id}").text  # plain log: the path as is
    log.unlink()
    log.with_name(log.name + ".gz").write_bytes(b"x")
    html = client.get(f"/jobs/{job_id}").text
    assert rel + ".gz" in section(html, "job-session")


def test_jobs_list_shows_minutes(client_with_backfilled_job):
    client, job_id = client_with_backfilled_job
    html = client.get("/jobs").text
    row = next(r for r in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S) if f"/jobs/{job_id}" in r)
    cells = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row)]
    assert cells[-1] == "20.0"


@pytest.fixture
def multi_project_jobs_client(db_path: Path):
    """A client with jobs in two projects."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = open_db(db_path)
    try:
        write_jobs(conn)
        other_project = metrics.upsert_project(conn, OTHER)
        m1 = metrics.upsert_milestone(conn, other_project, "m1")
        other_run = metrics.upsert_run(conn, other_project, "20261001-100000")
        t = metrics.upsert_ticket(conn, other_project, "m1-01-test", milestone_id=m1)
        job = metrics.start_job(
            conn,
            other_run,
            ticket_id=t,
            milestone_id=m1,
            role="developer",
            agent=OTHER_LOCAL,
            attempt=1,
            started="2026-10-01T10:00:00+02:00",
        )
        metrics.finish_job(
            conn,
            job,
            ended="2026-10-01T10:10:00+02:00",
            outcome="passed",
            tokens_in=10_000,
            tokens_out=1_000,
        )
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_jobs_shows_every_project_newest_first(multi_project_jobs_client):
    html = multi_project_jobs_client.get("/jobs").text
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    tbody_rows = [r for r in rows if "<td" in r and "<th" not in r]
    assert len(tbody_rows) >= 13
    # The newest job (from coucou, 2026-09-30) should come first
    first_row = tbody_rows[0]
    assert "proj" in first_row
    assert "coucou" in first_row


def test_jobs_shows_plates_for_each_project(multi_project_jobs_client):
    html = multi_project_jobs_client.get("/jobs").text
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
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


@pytest.fixture
def single_project_jobs_client(db_path: Path) -> TestClient:
    """A client with only the coucou project (no Project column on Jobs)."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = open_db(db_path)
    try:
        write_jobs(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_with_one_project_jobs_has_no_project_column(single_project_jobs_client):
    html = single_project_jobs_client.get("/jobs").text
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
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


def test_headings_as_whole_list_one_and_many_projects(db_path, tmp_path):
    """Headings asserted as a whole list, in order, with one project and with more than one."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from runner import metrics

    # Single project database: only coucou
    single_db = tmp_path / "single.db"
    conn = metrics.open_db(single_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(conn, project, "20260930-100000")
        t = metrics.upsert_ticket(conn, project, "f1-01-test", milestone_id=f1)
        metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-09-30T10:00:00+02:00",
        )
        metrics.finish_job(
            conn,
            metrics.upsert_ticket(conn, project, "f1-01-test", milestone_id=f1),
            ended="2026-09-30T10:10:00+02:00",
            outcome="passed",
        )
    finally:
        conn.close()

    app = create_app(single_db, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    html = client.get("/jobs").text
    thead = re.search(r"<thead><tr>(.*?)</tr></thead>", html, re.S)
    assert thead
    headers = re.findall(r"<th[^>]*>(.*?)</th>", thead.group(1), re.S)
    headers = [re.sub(r"<[^>]+>", " ", h).strip() for h in headers]
    assert headers == ["Started", "Ticket or card", "Role", "Agent", "Outcome", "Minutes"]

    # Multi project database: coucou and other
    multi_db = tmp_path / "multi.db"
    conn = metrics.open_db(multi_db)
    try:
        p1 = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, p1, "f1")
        run = metrics.upsert_run(conn, p1, "20260930-100000")
        t = metrics.upsert_ticket(conn, p1, "f1-01-test", milestone_id=f1)
        metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-09-30T10:00:00+02:00",
        )
        metrics.finish_job(
            conn,
            metrics.upsert_ticket(conn, p1, "f1-01-test", milestone_id=f1),
            ended="2026-09-30T10:10:00+02:00",
            outcome="passed",
        )
        p2 = metrics.upsert_project(conn, OTHER)
        m1 = metrics.upsert_milestone(conn, p2, "m1")
        other_run = metrics.upsert_run(conn, p2, "20261001-100000")
        t2 = metrics.upsert_ticket(conn, p2, "m1-01-test", milestone_id=m1)
        metrics.start_job(
            conn,
            other_run,
            ticket_id=t2,
            milestone_id=m1,
            role="developer",
            agent=OTHER_LOCAL,
            attempt=1,
            started="2026-10-01T10:00:00+02:00",
        )
        metrics.finish_job(
            conn,
            metrics.upsert_ticket(conn, p2, "m1-01-test", milestone_id=m1),
            ended="2026-10-01T10:10:00+02:00",
            outcome="passed",
        )
    finally:
        conn.close()

    app = create_app(multi_db, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    html = client.get("/jobs").text
    thead = re.search(r"<thead><tr>(.*?)</tr></thead>", html, re.S)
    assert thead
    headers = re.findall(r"<th[^>]*>(.*?)</th>", thead.group(1), re.S)
    headers = [re.sub(r"<[^>]+>", " ", h).strip() for h in headers]
    assert headers == [
        "Started",
        "Project",
        "Ticket or card",
        "Role",
        "Agent",
        "Outcome",
        "Minutes",
    ]


def test_job_detail_page_shows_own_project(client_with_jobs):
    """A job page's top bar and links carry its own project, never the ticket's name."""
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    # The project plate should show "coucou" in the top bar area
    assert "proj" in html
    assert "coucou" in html
    # Links should carry ?project=coucou, not the ticket id
    assert "?project=coucou" in html


def test_ticket_cell_names_the_card_for_ticketless_review(client_with_jobs, db_path):
    """f62-03: a ticketless review's Ticket cell is F158 linked to /planning/f158; a developer
    job keeps its ticket link; a ticketless job of another role keeps "–"."""
    from factory_dashboard.jobs import list_jobs

    client, _failed_id, _esc_id = client_with_jobs

    # Add a ticketless review job with a milestone
    conn = open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        f158 = metrics.upsert_milestone(
            conn,
            project,
            "f158-milestones-don-t-show-me-their",
            title="Milestones don't show their own details",
        )
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20260930-100000'").fetchone()["id"]
        metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f158,
            role="review",
            agent=OPUS,
            attempt=1,
            started="2026-09-30T10:30:00+02:00",
        )
        # A ticketless job of a role that does not name its card
        metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f158,
            role="direction",
            agent=OPUS,
            attempt=1,
            started="2026-09-30T10:40:00+02:00",
        )
    finally:
        conn.close()

    html = client.get("/jobs").text
    ticket_cells: dict[str, str] = {}
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S):
        link = re.search(r'href="/jobs/(\d+)', row)
        cells = re.findall(r'<td class="id">(.*?)</td>', row, re.S)
        if link and cells:
            ticket_cells[link.group(1)] = cells[0].strip()

    conn = open_db(db_path)
    try:
        conn.row_factory = sqlite3.Row
        jobs, _, _ = list_jobs(conn, PROJECT)
    finally:
        conn.close()

    review_job = next(j for j in jobs if j.role == "review" and not j.ticket)
    other_job = next(j for j in jobs if j.role == "direction" and not j.ticket)
    dev_job = next(j for j in jobs if j.role == "developer" and j.ticket)

    # The review's own Ticket cell: the card key, linked to that job's project
    assert ticket_cells[str(review_job.id)] == (
        f'<a href="/planning/f158?project={PROJECT}">F158</a>'
    )
    # A developer job keeps its exact ticket link
    assert ticket_cells[str(dev_job.id)] == (
        f'<a href="/tickets/{dev_job.ticket}?project={PROJECT}">{dev_job.ticket}</a>'
    )
    # A ticketless job of another role has the bare dash
    assert ticket_cells[str(other_job.id)] == "–"


def test_jobs_page_shows_page_plate(client_with_jobs):
    """The Jobs page starts with a page plate carrying the job count."""
    client, _, _ = client_with_jobs
    html = client.get("/jobs").text
    assert 'class="page-plate"' in html
    assert "<h1>Jobs</h1>" in html


def test_jobs_page_left_out_line_when_probe_jobs_exist(client_with_jobs, db_path):
    """Probe jobs are left out and counted (D3)."""
    client, _, _ = client_with_jobs

    # Add a probe job
    conn = open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20260930-100000'").fetchone()["id"]
        metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f1,
            role="probe",
            agent="claude-haiku",
            attempt=1,
            started="2026-09-30T10:45:00+02:00",
        )
        metrics.finish_job(
            conn,
            conn.execute("SELECT MAX(id) AS id FROM jobs").fetchone()["id"],
            ended="2026-09-30T10:45:01+02:00",
            outcome="passed",
        )
    finally:
        conn.close()

    html = client.get("/jobs").text
    # The probe job is neither listed nor counted
    assert "<td>probe</td>" not in html
    assert "<b>12</b>" in html
    assert "1 check that Claude is back is left out" in section(html, "jobs")


def test_jobs_page_all_link_shows_probe_jobs(client_with_jobs, db_path):
    """Setting all=1 lists probe jobs too."""
    client, _, _ = client_with_jobs

    # Add a probe job
    conn = open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20260930-100000'").fetchone()["id"]
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f1,
            role="probe",
            agent="claude-haiku",
            attempt=1,
            started="2026-09-30T10:45:00+02:00",
        )
        metrics.finish_job(
            conn,
            job_id,
            ended="2026-09-30T10:45:01+02:00",
            outcome="passed",
        )
    finally:
        conn.close()

    html = client.get("/jobs?all=1").text
    assert "<td>claude-haiku</td>" in html
    assert "left out" not in html


def test_jobs_filter_role_probe_lists_them(client_with_jobs, db_path):
    """role=probe lists only probe jobs."""
    client, _, _ = client_with_jobs

    # Add a probe job
    conn = open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20260930-100000'").fetchone()["id"]
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f1,
            role="probe",
            agent="claude-haiku",
            attempt=1,
            started="2026-09-30T10:45:00+02:00",
        )
        metrics.finish_job(
            conn,
            job_id,
            ended="2026-09-30T10:45:01+02:00",
            outcome="passed",
        )
    finally:
        conn.close()

    html = client.get("/jobs?role=probe").text
    assert "<td>claude-haiku</td>" in html
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    tbody_rows = [r for r in rows if 'href="/jobs/' in r]
    assert len(tbody_rows) == 1
    assert '<option value="probe" selected>' in html
    assert "left out" not in html


def select_options(html: str, name: str) -> list[tuple[str, str, bool]]:
    """Every option of the select ``name``, in order, as (value, words, selected)."""
    select = re.search(rf'<select name="{name}">(.*?)</select>', html, re.S)
    assert select, f"no select {name}"
    options = []
    for attributes, words in re.findall(r"<option([^>]*)>(.*?)</option>", select.group(1), re.S):
        value = re.search(r'value="([^"]*)"', attributes)
        assert value, f"option without a value in {name}: {words}"
        options.append((value.group(1), words.strip(), "selected" in attributes.split()))
    return options


FILTER_LISTS = {
    "agent": ["claude-opus", "claude-sonnet", LOCAL],
    "role": [
        "checkpoint",
        "developer",
        "direction",
        "escalation",
        "last-attempt",
        "lead-ticket",
        "review",
    ],
    "outcome": ["failed", "passed", "running"],
}


def test_jobs_page_has_select_filters(client_with_jobs):
    """Agent, Role and Outcome are select lists with 'any' first, then every value in order."""
    client, _, _ = client_with_jobs
    html = client.get("/jobs").text
    for name, values in FILTER_LISTS.items():
        assert select_options(html, name) == [
            ("", "any", False),
            *((value, value, False) for value in values),
        ]
    # Card and Ticket stay as text inputs
    assert '<input type="text" name="milestone"' in html
    assert '<input type="text" name="ticket"' in html


def test_jobs_page_selects_the_chosen_filters(client_with_jobs):
    """With a filter chosen in each list, that option is the only one selected in it."""
    client, _, _ = client_with_jobs
    chosen = {"agent": "claude-opus", "role": "escalation", "outcome": "passed"}
    html = client.get("/jobs", params=chosen).text
    for name, values in FILTER_LISTS.items():
        assert select_options(html, name) == [
            ("", "any", False),
            *((value, value, value == chosen[name]) for value in values),
        ]


def test_filter_plate_shows_matching_job_count(client_with_jobs, db_path):
    """With a filter set, the plate's number is the number of jobs that match."""
    client, _, _ = client_with_jobs
    # Count jobs matching the filter
    conn = open_db(db_path)
    try:
        matching = conn.execute(
            "SELECT COUNT(*) AS n FROM jobs j "
            "JOIN runs r ON r.id = j.run_id "
            "JOIN projects p ON p.id = r.project_id "
            "WHERE p.name = ? AND j.agent = ?",
            (PROJECT, LOCAL),
        ).fetchone()["n"]
    finally:
        conn.close()
    html = client.get(f"/jobs?agent={LOCAL}").text
    count_match = re.search(r'<div class="page-plate">.*?<b>(\d+)</b>', html, re.S)
    assert count_match
    assert int(count_match.group(1)) == matching


def test_jobs_page_shows_outcome_pills(client_with_jobs):
    """A passed row's pill is the green one and the running row's is the plain one,
    each read in that job's own row."""
    client, failed_id, _ = client_with_jobs
    html = client.get("/jobs").text
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", html, re.S)
    tbody_rows = [r for r in rows if 'href="/jobs/' in r]
    for row in tbody_rows:
        link_match = re.search(r'href="/jobs/(\d+)[?&]', row)
        if not link_match:
            continue
        job_id = int(link_match.group(1))
        # Extract the outcome cell
        outcome_cells = re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        outcome_text = " ".join(re.sub(r"<[^>]+>", " ", c).strip() for c in outcome_cells)
        if job_id == failed_id:
            assert 'class="pill critical"' in row
        elif "running" in outcome_text:
            assert 'class="pill good"' not in row
            assert 'class="pill critical"' not in row
        elif "passed" in outcome_text:
            assert 'class="pill good"' in row


def test_jobs_page_has_agent_colour_edge(client_with_jobs):
    """Each row carries the agent's colour as a left edge."""
    client, _, _ = client_with_jobs
    html = client.get("/jobs").text
    # The table has the edge class
    assert 'class="edge"' in html
    # Each row has a --who style
    rows = re.findall(r'<tr style="[^"]*--who: var\([^)]+\)[^"]*"', html)
    assert len(rows) == len(re.findall(r'href="/jobs/', html))


def test_jobs_page_keeps_filters_in_all_link(client_with_jobs, db_path):
    """The 'show all' link keeps active filters."""
    client, _, _ = client_with_jobs

    # Add a probe job
    conn = open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20260930-100000'").fetchone()["id"]
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f1,
            role="probe",
            agent="claude-haiku",
            attempt=1,
            started="2026-09-30T10:45:00+02:00",
        )
        metrics.finish_job(
            conn,
            job_id,
            ended="2026-09-30T10:45:01+02:00",
            outcome="passed",
        )
    finally:
        conn.close()

    html = client.get("/jobs?agent=claude-opus").text
    # No check by this agent: nothing is left out
    assert "left out" not in html

    html = client.get("/jobs?agent=claude-haiku&outcome=passed").text
    href = f"/jobs?project={PROJECT}&amp;agent=claude-haiku&amp;outcome=passed&amp;all=1"
    assert f'href="{href}"' in html


@pytest.mark.parametrize("key", ["F314", "f314", "f314-say-why"])
def test_card_filter_takes_a_short_or_long_key(client_with_jobs, db_path, key):
    client, _, _ = client_with_jobs
    conn = open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        card = metrics.upsert_milestone(conn, project, "f314-say-why")
        run = metrics.upsert_run(conn, project, "20260930-100000")
        job = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=card,
            role="review",
            agent=OPUS,
            attempt=1,
            started="2026-09-30T10:45:00+02:00",
        )
    finally:
        conn.close()

    html = client.get(f"/jobs?milestone={key}").text
    assert re.findall(r'href="/jobs/(\d+)', html) == [str(job)]
    assert "No jobs match" in client.get("/jobs?milestone=f31").text


def test_job_page_what_and_time_are_one_panel(client_with_jobs):
    """What and Time and tokens are one panel, headed by role and attempt."""
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    main = section(html, "job-main")
    assert "direction" in main
    assert "attempt 1" in main
    assert "failed" in main


def test_job_page_readouts_show_minutes_tokens_cost_steps(client_with_jobs):
    """Readouts asserted as a whole list of (number, words) for a job that has all eight,
    in the order Minutes, Tokens read, Cached, Written, Cost, Steps, Requests, Refused."""
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    readout_divs = re.findall(r'<div class="[^"]*readout[^"]*">.*?</div>', html, re.S)
    readouts: list[tuple[str, str]] = []
    for div in readout_divs:
        num_match = re.search(r"<b>(.*?)</b>", div)
        word_match = re.search(r"<span>(.*?)</span>", div)
        assert num_match and word_match, f"readout div missing b or span: {div}"
        num = num_match.group(1)
        words = word_match.group(1)
        readouts.append((num, words))
    expected: list[tuple[str, str]] = [
        ("7.0", "Minutes"),
        ("200k", "Tokens read"),
        ("50k", "Cached"),
        ("10k", "Written"),
        ("$1.00", "Cost"),
        ("100", "Steps"),
        ("50", "Requests"),
        ("3", "Refused"),
    ]
    assert readouts == expected


def test_job_page_no_readouts_box_when_running(client_with_jobs, db_path):
    """A running job with no number yet draws no readouts box."""
    client, _, _ = client_with_jobs
    conn = open_db(db_path)
    try:
        run_row = conn.execute("SELECT id FROM jobs WHERE outcome = 'running' LIMIT 1").fetchone()
        running_id = run_row["id"] if run_row else 0
    finally:
        conn.close()
    html = client.get(f"/jobs/{running_id}").text
    assert 'class="readouts"' not in html


def test_job_page_no_readout_drawn_when_value_is_none(client_with_jobs):
    """A readout with no value isn't drawn."""
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    readouts_section = re.search(r'<div class="readouts">(.*?)</div>', html, re.S)
    assert readouts_section
    # "Peak context" is not a readout (it's in the peak context block)
    assert "Peak context" not in readouts_section.group(1)


def add_job(db_path: Path, *, ended: str, gates: list[dict[str, object]] | None = None) -> int:
    """A passed job started at 10:30 with no number but what ``ended`` and ``gates`` give it."""
    conn = open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        run = metrics.upsert_run(conn, project, "20260930-100000")
        job = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=None,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-09-30T10:30:00+02:00",
        )
        metrics.finish_job(conn, job, ended=ended, outcome="passed", gates=gates)
    finally:
        conn.close()
    return job


def test_job_page_no_readouts_box_when_it_ended_as_it_started(client_with_jobs, db_path):
    client, _, _ = client_with_jobs
    job_id = add_job(db_path, ended="2026-09-30T10:30:00+02:00")
    assert 'class="readouts"' not in client.get(f"/jobs/{job_id}").text


def test_job_page_no_checks_panel_when_no_gates(client_with_jobs):
    """A job with no checks has no "Checks" heading."""
    client, _, esc_id = client_with_jobs
    assert "<h2>Checks</h2>" not in client.get(f"/jobs/{esc_id}").text


def test_job_page_peak_context_keeps_meter(client_with_jobs):
    """Peak context keeps its meter."""
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    main = section(html, "job-main")
    assert "Peak context" in main
    assert 'class="meter"' in html


def test_job_page_edit_streak_keeps_words(client_with_backfilled_job, db_path):
    """Edits in a row without a test keep their words."""
    client, job_id = client_with_backfilled_job
    # Add edit_streak to the backfilled job
    conn = open_db(db_path)
    try:
        conn.execute("UPDATE jobs SET edit_streak = 5 WHERE id = ?", (job_id,))
    finally:
        conn.close()
    html = client.get(f"/jobs/{job_id}").text
    main = section(html, "job-main")
    assert "edits in a row without running a test" in main


def test_job_page_checks_as_stations_in_order(client_with_jobs):
    """Each check is a station with its name and pass or fail in words, in order."""
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    checks = section(html, "job-checks")
    # lint passes before tests fails
    lint_pos = checks.index("lint")
    tests_pos = checks.index("tests")
    assert lint_pos < tests_pos
    assert "pass" in checks
    assert "fail" in checks


def test_job_page_check_lamp_green_or_red(client_with_jobs):
    """Each station has a lamp: green for pass, red for fail."""
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    # Green lamp on pass
    assert 'class="ok"' in html
    # Red lamp on fail
    assert 'class="no"' in html


def test_job_page_check_seconds_shown_when_1_or_more(client_with_jobs):
    """Seconds show when they are 1 or more."""
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    # lint has 2.0 seconds (>= 1)
    assert "2.0s" in html
    # tests has 30.0 seconds (>= 1)
    assert "30.0s" in html


def test_job_page_check_seconds_format(client_with_jobs):
    """A check that took 0.4 s shows no seconds and one that took 2 s shows "2.0s",
    each read in its own station, with its own lamp and its own log as the title."""
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    stations = {
        body.split()[0]: (lamp, title, " ".join(re.sub(r"<[^>]+>", " ", body).split()))
        for lamp, title, body in re.findall(
            r'<li class="([^"]*)" title="([^"]*)">(.*?)</li>', html, re.S
        )
    }
    assert stations["format"] == ("no", "format log", "format fail")
    assert stations["lint"] == ("ok", "lint log", "lint pass 2.0s")


def test_job_page_refused_commands_shows_once(client_with_jobs):
    """A job with 3 refused commands shows "Refused" once, as a readout."""
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    main = section(html, "job-main")
    # "Refused" appears as a readout label exactly once
    count = main.count("Refused")
    assert count == 1, f"expected 'Refused' once, found {count} times"
    # The readout value is 3
    assert ">3</b>" in html


def test_job_page_check_log_path_as_hover_title(client_with_jobs):
    """A check's log path is its hover title."""
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    assert 'title="FAIL"' in html or 'title="ok"' in html


def test_job_page_checks_heading_when_has_gates(client_with_jobs):
    """A job with checks has a "Checks" heading drawn by .panel > h2."""
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    assert "<h2>Checks</h2>" in html


def test_job_page_no_session_panel_when_no_session_or_log(client_with_jobs):
    """A job with no session or log has no Session heading."""
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    assert "<h2>Session</h2>" not in html


def test_job_page_session_heading_when_has_session(client_with_jobs, db_path):
    """A job with session_id and log_path has a "Session" heading drawn by .panel > h2."""
    client, _, _ = client_with_jobs
    conn = open_db(db_path)
    try:
        session_job = metrics.upsert_ticket(
            conn, metrics.upsert_project(conn, PROJECT), "f1-session-job"
        )
        f1 = conn.execute("SELECT id FROM milestones WHERE key = 'f1' LIMIT 1").fetchone()["id"]
        f1_run = conn.execute(
            "SELECT id FROM runs WHERE run_dir = '20260930-100000' LIMIT 1"
        ).fetchone()["id"]
        job_id = metrics.start_job(
            conn,
            f1_run,
            ticket_id=session_job,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-09-30T10:30:00+02:00",
        )
        metrics.finish_job(
            conn,
            job_id,
            ended="2026-09-30T10:35:00+02:00",
            outcome="passed",
            session_id="sess-abc123",
            log_path="job.log",
        )
    finally:
        conn.close()
    html = client.get(f"/jobs/{job_id}").text
    assert "<h2>Session</h2>" in html


def test_job_page_no_panel_heading_caption_listed(client_with_jobs):
    """No panel heading has a caption that lists its fields."""
    client, failed_id, _ = client_with_jobs
    html = client.get(f"/jobs/{failed_id}").text
    # The old format had <span class="src">captions</span> in headings
    assert 'class="src"' not in html


# --- in a browser ---------------------------------------------------------------------------

ORIGIN = "http://127.0.0.1:8765"


@pytest.fixture
def page(page):
    """pytest-playwright's page, failing on any error the page throws."""
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    yield page
    assert errors == [], f"factory.js threw: {errors}"


def open_page(page, client, path, *, origin=ORIGIN) -> None:
    """Open ``path`` in the browser, every request answered by ``client``."""
    from pathlib import Path as P

    STATIC = P(__file__).parents[2] / "factory_dashboard" / "static"

    def serve(route) -> None:
        request = route.request
        p = request.url.removeprefix(origin).split("?", 1)[0]
        if p.startswith("/static/"):
            route.fulfill(path=str(STATIC / p.removeprefix("/static/")))
            return
        headers = request.all_headers()
        if request.method == "POST":
            response = client.post(
                request.url.removeprefix(origin),
                content=request.post_data or "",
                headers={
                    k: headers[k] for k in ("hx-request", "origin", "content-type") if k in headers
                },
            )
        else:
            response = client.get(request.url.removeprefix(origin))
        route.fulfill(
            status=response.status_code,
            body=response.text,
            content_type="text/html; charset=utf-8",
        )

    page.route(f"{origin}/**", serve)
    page.goto(f"{origin}{path}")


def test_job_page_stations_wrap_at_390px(page, client_with_jobs, db_path):
    """At 390 px wide eight checks wrap and the page doesn't scroll sideways."""
    page.set_viewport_size({"width": 390, "height": 844})
    client, _, _ = client_with_jobs
    gates = [{"name": f"check-{i}", "ok": True, "seconds": 2.0, "log": "ok"} for i in range(8)]
    job_id = add_job(db_path, ended="2026-09-30T10:35:00+02:00", gates=gates)
    open_page(page, client, f"/jobs/{job_id}")
    stations = page.locator(".job-checks .stations li")
    assert stations.count() == 8
    assert len({stations.nth(i).bounding_box()["y"] for i in range(8)}) > 1
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


@pytest.mark.parametrize("width", [360, 390, 1200])
def test_job_page_station_names_stay_in_their_own_station(page, client_with_jobs, db_path, width):
    """F440 review: with the checks' real names, a long one ran into the next station."""
    client, _, _ = client_with_jobs
    names = ("max-diff", "protected-files", "no-new-dependencies", "translations", "lint", "tests")
    gates = [{"name": name, "ok": True, "seconds": 2.0, "log": "ok"} for name in names]
    job_id = add_job(db_path, ended="2026-09-30T10:35:00+02:00", gates=gates)
    page.set_viewport_size({"width": width, "height": 844})
    open_page(page, client, f"/jobs/{job_id}")
    page.evaluate("() => document.fonts.ready")
    spilled = page.locator(".job-checks .stations li").evaluate_all(
        """found => found.filter((li) => {
            const words = document.createRange();
            words.selectNodeContents(li);
            return words.getBoundingClientRect().right > li.getBoundingClientRect().right;
        }).map((li) => li.innerText)"""
    )
    assert spilled == []


def test_projects_setup_stations_do_not_wrap(page, client_with_jobs):
    """The job page's station styles touch no other page."""
    client, _, _ = client_with_jobs
    open_page(page, client, "/projects")
    wraps = page.locator(".projects-page .stations").evaluate_all(
        "found => found.map((e) => getComputedStyle(e).flexWrap)"
    )
    assert wraps and set(wraps) == {"nowrap"}
