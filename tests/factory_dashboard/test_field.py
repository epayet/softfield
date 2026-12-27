from datetime import UTC, datetime, timedelta

from factory_dashboard import queries
from factory_dashboard.field import rounding
from runner import metrics

NOW = datetime(2026, 10, 6, 12, tzinfo=UTC)


def test_rounding_lists_the_cards_whose_review_job_waits_at_the_moment(tmp_path):
    db = tmp_path / "metrics.sqlite"
    conn = metrics.open_db(db)
    try:
        project = metrics.upsert_project(conn, "shop")
        conn.execute(
            "INSERT INTO work_queue (project_id, kind, subject, created) VALUES (?, ?, ?, ?)",
            (project, "review", "f7-a-card", NOW.isoformat()),
        )
        conn.commit()
    finally:
        conn.close()
    reader = queries.connect(db)
    try:
        assert rounding(reader, "shop", NOW) == (set(), {"f7"})
        assert rounding(reader, "shop", NOW - timedelta(minutes=1)) == (set(), set())
    finally:
        reader.close()
