"""Tests for ``factory_dashboard.overview_page``: what one request of the Overview builds
(F228), and the light poll of every other page (F324 D7)."""

from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from runner import metrics
from tests.factory_dashboard.conftest import NOW, OTHER, PROJECT
from tests.factory_dashboard.test_overview import _live_facts, _status, planning_tab

# --- F228-02: one floor per request -------------------------------------------------------


def _counted(monkeypatch: pytest.MonkeyPatch, module: object, name: str) -> list[int]:
    """``module.name`` wrapped to count its calls: one entry a call."""
    original = getattr(module, name)
    calls: list[int] = []

    def counting(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        return original(*args, **kwargs)

    monkeypatch.setattr(module, name, counting)
    return calls


@pytest.mark.parametrize("path", ["/", "/live"])
def test_one_request_builds_the_board_once(client, monkeypatch, path):
    """F228 D3: the Overview and its 5-second refresh build the board once, not four times:
    once a project since F132 (the fixture has two)."""
    from factory_dashboard import board

    calls = _counted(monkeypatch, board, "_cards")
    assert client.get(path).status_code == 200
    assert len(calls) == 2


@pytest.mark.parametrize("path", ["/", "/live"])
def test_one_request_builds_the_floor_once(client, monkeypatch, path):
    """F228 D3: the Overview and its 5-second refresh build the floor once, not three times:
    one floor for every project since F132 D9 (the fixture has two)."""
    from factory_dashboard import line

    calls = _counted(monkeypatch, line, "trips")
    assert client.get(path).status_code == 200
    assert len(calls) == 1


# --- F324-04: the light poll for the top bar ----------------------------------------------------


def _open_work(db_path: Path) -> None:
    """An open item and two open proposals on coucou, a ripe card, and an item elsewhere."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        thread = metrics.planner_thread(conn, project, "f7", NOW.isoformat())
        proposals = [
            {"id": "adr-9", "kind": "adr", "title": "ADR 9", "path": ".softfield/adr/9-one.md"},
            {"id": "plan", "kind": "plan", "title": "Two", "path": None},
        ]
        metrics.add_planner_message(
            conn, thread["id"], "lead", NOW.isoformat(), "A reply.", proposals=proposals
        )
        metrics.upsert_owner_item(conn, project, "planning", "f7", text="The lead answered.")
        metrics.upsert_owner_item(conn, project, "adr", "ADR 9", text="A decision.")
        ripe = metrics.upsert_milestone(
            conn, project, "f30", title="Ripe", status="review", signoff={"changed": "Ripe."}
        )
        metrics.upsert_ticket(
            conn, project, "f30-01-ripe", milestone_id=ripe, kind="developer", state="done"
        )
        other = metrics.upsert_project(conn, OTHER)
        metrics.upsert_owner_item(conn, other, "adr", "ADR 1", text="Another project's.")
    finally:
        conn.close()


def _bar_and_live(client: Any, monkeypatch: pytest.MonkeyPatch, name: str) -> str:
    """``/live/bar`` builds no board and says what ``/live`` says; the bar's HTML."""
    from factory_dashboard import board

    live = client.get(f"/live?project={name}").text
    boards = _counted(monkeypatch, board, "board")
    response = client.get(f"/live/bar?project={name}")
    assert response.status_code == 200
    bar: str = response.text
    assert boards == []
    assert _live_facts(bar) == _live_facts(live)
    assert planning_tab(bar) == planning_tab(live)
    assert _status(bar) == _status(live)
    return bar


@pytest.mark.parametrize("name", [PROJECT, OTHER])
@pytest.mark.parametrize("age", [timedelta(seconds=30), timedelta(minutes=3)])
def test_the_bar_poll_says_what_live_says_and_builds_no_board(
    serve, db_path, monkeypatch, name, age
):
    """F324 D7: the same notices, all done, Planning count and status, with a running runner
    and with one that stopped (its own notices and the queue's)."""
    client = serve(heartbeat_age=age)
    _open_work(db_path)
    bar = _bar_and_live(client, monkeypatch, name)
    assert _live_facts(bar)[1]
    if name == PROJECT:
        assert planning_tab(bar) != "Planning"
    for drawn in ("needs-you", "now", "queue", "allowance"):
        assert f'id="{drawn}"' not in bar


def test_the_bar_poll_says_all_done_as_live_does(serve_between, monkeypatch):
    client = serve_between(activity="check-all on main")
    bar = _bar_and_live(client, monkeypatch, PROJECT)
    assert _live_facts(bar)[2] == "true"


def test_the_bar_poll_counts_an_archived_projects_desk_as_live_does(
    serve_between, db_path, monkeypatch
):
    """F262 D4: an archived project has no floor, so ``/live`` counts no sign-off of it."""
    client = serve_between(activity="check-all on main")
    _open_work(db_path)
    conn = metrics.open_db(db_path)
    try:
        metrics.set_project_paused(conn, PROJECT, metrics.ARCHIVED)
    finally:
        conn.close()
    _bar_and_live(client, monkeypatch, PROJECT)
