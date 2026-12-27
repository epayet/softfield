"""Tests for ``factory_dashboard.planning_page``: the factory tile (f6-06) and what one GET of
``/planning`` builds (F324 D2)."""

from datetime import timedelta
from typing import Any

from runner import metrics
from tests.factory_dashboard.conftest import LOCAL, OPUS, _at
from tests.factory_dashboard.test_planning import _page, _tile, _write


def test_the_factory_tile_names_the_running_ticket(planning, serve):
    """No message pending: the tile names the job, and says planning goes first."""
    tile = _tile(_page(serve()), "factory-now")
    assert f"Running f1-04-live on {LOCAL}, attempt 2, 12 min." in tile
    assert "Your next reply" not in tile
    assert "planning goes first" in tile


def test_the_factory_tile_says_the_pause_while_its_job_finishes(planning, db_path, serve):
    """2026-11-18: the top bar said "Paused by you" while this tile said only "Running …":
    the job running under a pause finishes, then nothing but planning runs."""
    client = serve()
    since = _at(timedelta(minutes=20))
    _write(db_path, lambda conn: metrics.add_usage_event(conn, "runner", since, "pause"))
    tile = _tile(_page(client), "factory-now")
    assert "Paused by you since 11:40: this job finishes, then only your planning runs." in tile
    assert f"Running f1-04-live on {LOCAL}" in tile
    _write(
        db_path,
        lambda conn: metrics.add_usage_event(
            conn, "runner", since, "pause", resets_at=_at(timedelta(minutes=5))
        ),
    )
    assert "Paused by you" not in _tile(_page(client), "factory-now")


def test_a_pending_message_says_when_the_reply_comes(planning, db_path, serve):
    """An open planner row: answered after the running job, which ran past its typical
    10 min; after a planner job whose row isn't this thread's, and nothing says "writing" (F84:
    every thread said the lead was writing its reply)."""
    _write(
        db_path,
        lambda conn: metrics.queue_job(
            conn, planning, "planner", "general#1", "a message", _at(timedelta(minutes=5))
        ),
    )
    client = serve()
    assert "Your next reply: after f1-04-live, any minute now." in _tile(
        _page(client), "factory-now"
    )

    def planner_job(conn) -> None:
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-113500'").fetchone()
        metrics.start_job(
            conn,
            run["id"],
            ticket_id=None,
            milestone_id=None,
            role="planner",
            agent=OPUS,
            attempt=1,
            started=_at(timedelta(minutes=1)),
        )

    _write(db_path, planner_job)
    tile = _tile(_page(client), "factory-now")
    assert "Your next reply: after the lead's reply." in tile
    assert "writing" not in tile.lower()
    assert "Running f1-04-live" in tile


# --- one desk per GET (F324 D2) ---------------------------------------------------------------


def test_one_get_builds_one_desk(planning, db_path, serve, monkeypatch):
    """F324 D2: one GET of /planning builds one desk, not two: the page passes its
    planning_count to render, so top_bar builds no second desk."""
    from factory_dashboard.planning import desk as desk_func

    calls: list[int] = []

    def counting(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        return desk_func(*args, **kwargs)

    monkeypatch.setattr("factory_dashboard.planning.desk", counting)
    client = serve()
    client.get("/planning")
    assert len(calls) == 1
