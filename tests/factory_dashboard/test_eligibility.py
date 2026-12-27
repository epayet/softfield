"""The Agents page's eligibility panel (f1-31, f2-11): who earned a role from review replays
(`runner bench --review`), and why not."""

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from factory_dashboard import queries
from runner import metrics
from tests.factory_dashboard.conftest import NOW, OTHER_REVIEWER, PROJECT, REVIEWER, _job


def _panel(html: str) -> str:
    start = html.index('id="eligibility"')
    return html[start : html.index("</section>", start)]


def _row(panel: str, agent: str) -> str:
    start = panel.index(agent)
    return panel[start : panel.index("</tr>", start)]


def write_review_benches(conn: sqlite3.Connection) -> None:
    """On top of ``write_fixture``, review replays (`runner bench --review`) and no shadow:
    ``OTHER_REVIEWER`` replayed checkpoints of f1 and m4 and is rated 8.5 (eligible, 2
    replays); ``REVIEWER`` replayed f1 only and is rated 6 (not eligible, 1 replay; its refused
    m4 replay doesn't count)."""
    project = metrics.upsert_project(conn, PROJECT)
    run = metrics.upsert_run(conn, project, "bench-20261001-110000", command="bench")
    replays = (
        (OTHER_REVIEWER, "f1", "passed"),
        (OTHER_REVIEWER, "m4", "passed"),
        (REVIEWER, "f1", "passed"),
        (REVIEWER, "m4", "refused"),
    )
    for attempt, (agent, milestone, outcome) in enumerate(replays, start=1):
        _job(
            conn,
            run,
            metrics.upsert_milestone(conn, project, milestone),
            None,
            "bench",
            agent,
            attempt,
            outcome,
            note=queries.review_note(attempt, 1, 0, 1) if outcome == "passed" else "quota",
        )
    metrics.add_rating_change(
        conn, OTHER_REVIEWER, "reviewing", 6, 8.5, at="2026-09-30T11:00:00+02:00"
    )
    metrics.add_rating_change(conn, REVIEWER, "reviewing", 5, 6, at="2026-09-30T11:00:00+02:00")


@pytest.fixture
def review_client(db_path: Path) -> TestClient:
    """A client over the fixture plus ``write_review_benches``'s rows."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = metrics.open_db(db_path)
    try:
        write_review_benches(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_an_agent_is_eligible_from_review_replays_alone(review_client):
    page = review_client.get("/agents")
    assert page.status_code == 200
    panel = _panel(page.text)
    assert "Review replays" in panel and "Shadow" not in panel
    row = _row(panel, OTHER_REVIEWER)
    assert "checkpoint" in row
    assert "eligible" in row
    assert "replayed" not in row


def test_an_agent_missing_bars_shows_the_reasons_and_its_replays(review_client):
    row = _row(_panel(review_client.get("/agents").text), REVIEWER)
    assert "rated 6, needs 8" in row
    assert "replayed checkpoints of 1 milestone, needs 2" in row
    assert ">1<" in row  # its refused replay doesn't count


def test_the_eligible_agent_counts_its_replays(review_client):
    row = _row(_panel(review_client.get("/agents").text), OTHER_REVIEWER)
    assert ">2<" in row


def test_an_agent_that_never_replayed_a_checkpoint_is_not_listed(review_client):
    panel = _panel(review_client.get("/agents").text)
    assert "local-qwen3.6-35b-a3b" not in panel


def test_without_review_replays_the_panel_says_so(client):
    panel = _panel(client.get("/agents").text)
    assert "No agent has replayed a checkpoint yet" in panel
    assert "softfield bench --review" in panel
