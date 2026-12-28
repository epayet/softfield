import json
import re
import sqlite3
from datetime import timedelta
from pathlib import Path
from typing import Any, cast

import pytest
from fastapi.testclient import TestClient

from runner import metrics
from runner.approvals import BUILT
from runner.planner import RUNNER
from tests.factory_dashboard.conftest import (
    LOCAL,
    NOW,
    PROJECT,
    _at,
    open_page,
)


def _say_planted_to_build(conn, project, card: str = "f1"):
    """Add a runner BUILT line to a card's thread so its card shows as built."""
    thread = metrics.planner_thread(conn, project, card, NOW.isoformat())
    metrics.add_planner_message(conn, thread["id"], RUNNER, NOW.isoformat(), BUILT)
    conn.commit()


def charts(html: str) -> dict[str, object]:
    """Each chart's kind and its JSON data block (f1 D5)."""
    found = re.findall(
        r'<div[^>]*data-chart="([a-z-]+)"[^>]*></div>\s*'
        r'<script type="application/json">(.*?)</script>',
        html,
        re.S,
    )
    return {kind: json.loads(data) for kind, data in found}


def write_milestones(conn: sqlite3.Connection) -> None:
    """On top of ``write_fixture``: two done milestones (f1, m4), two in-progress (f2, f10),
    and two not-started (f5, f3) for ordering tests."""
    project = metrics.upsert_project(conn, PROJECT)
    metrics.upsert_milestone(
        conn,
        project,
        "f1",
        status="done",
        ended="2026-10-01T10:00:00+02:00",
    )
    metrics.upsert_milestone(
        conn,
        project,
        "m4",
        status="done",
        ended="2026-09-25T10:00:00+02:00",
    )
    f2 = metrics.upsert_milestone(
        conn,
        project,
        "f2",
        title="The factory reviews itself",
        status="in progress",
        started=_at(timedelta(days=1)),
    )
    f2_run = metrics.upsert_run(conn, project, "20261002-120000", command="milestone f2")
    f2_ticket = metrics.upsert_ticket(
        conn,
        project,
        "f2-01-test",
        milestone_id=f2,
        kind="developer",
        state="running",
    )
    f2_job = metrics.start_job(
        conn,
        f2_run,
        ticket_id=f2_ticket,
        milestone_id=f2,
        role="developer",
        agent=LOCAL,
        attempt=1,
        started="2026-10-02T12:00:00+02:00",
    )
    metrics.finish_job(
        conn,
        f2_job,
        ended="2026-10-02T12:10:00+02:00",
        outcome="passed",
        tokens_in=10_000,
        tokens_out=1_000,
    )
    f10 = metrics.upsert_milestone(
        conn,
        project,
        "f10",
        title="F10 milestone",
        status="in progress",
        started=_at(timedelta(days=2)),
    )
    f10_run = metrics.upsert_run(conn, project, "20261001-100000", command="milestone f10")
    f10_ticket = metrics.upsert_ticket(
        conn,
        project,
        "f10-01-test",
        milestone_id=f10,
        kind="developer",
        state="running",
    )
    f10_job = metrics.start_job(
        conn,
        f10_run,
        ticket_id=f10_ticket,
        milestone_id=f10,
        role="developer",
        agent=LOCAL,
        attempt=1,
        started="2026-10-01T10:00:00+02:00",
    )
    metrics.finish_job(
        conn,
        f10_job,
        ended="2026-10-01T10:10:00+02:00",
        outcome="passed",
        tokens_in=10_000,
        tokens_out=1_000,
    )
    metrics.upsert_milestone(
        conn,
        project,
        "f5",
        title="F5 milestone",
        state="idea",
        status="ready",
    )
    metrics.upsert_milestone(
        conn,
        project,
        "f3",
        title="F3 milestone",
        state="idea",
        status="ready",
    )
    # the queue's list (ADR 45): F3, then F5; the rest after, by card number
    metrics.set_board_order(conn, project, ["f3", "f5"])


@pytest.fixture
def milestones_client(db_path: Path) -> TestClient:
    """A client for the dashboard over the fixture with ``write_milestones``'s rows."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = metrics.open_db(db_path)
    try:
        write_milestones(conn)
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_milestones_page_answers_200(milestones_client):
    resp = milestones_client.get("/milestones")
    assert resp.status_code == 200


def test_milestones_groups_and_sorts_correctly(milestones_client):
    """Harvested (done) first by end date, then not-harvested: in progress (by latest job),
    then not started (by priority).

    Harvested: F1 (ended 2026-10-01) before M4 (ended 2026-09-25).
    In progress: F2 (job 2026-10-02) before F10 (job 2026-10-01).
    Not started: F3 (priority 2) before F5 (priority 10).
    """
    html = milestones_client.get("/milestones").text
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    key_cells = []
    for row in rows:
        tds = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)
        tds = [re.sub(r"<[^>]+>", " ", c).strip() for c in tds]
        if tds:
            key_cells.append(tds[0])
    f2_pos = key_cells.index("F2")
    f10_pos = key_cells.index("F10")
    f3_pos = key_cells.index("F3")
    f5_pos = key_cells.index("F5")
    f1_pos = key_cells.index("F1")
    m4_pos = key_cells.index("M4")
    # Harvested group: F1 (ended 2026-10-01) before M4 (ended 2026-09-25).
    assert f1_pos < m4_pos, "Done milestones should be ordered by end date, most recent first"
    # In-progress group: F2 (more recent job) before F10.
    assert f2_pos < f10_pos, (
        "In-progress milestones should be ordered by latest job, most recent first"
    )
    # Not-started group: F3 (priority 2) before F5 (priority 10).
    assert f3_pos < f5_pos, "Not-started milestones should be ordered by priority, lower first"
    # Harvested group comes before not-harvested group.
    assert f1_pos < f2_pos, "Harvested milestones should come before not-harvested"
    assert m4_pos < f3_pos, "Last harvested should come before first not-harvested"


def test_done_milestones_newest_first(milestones_client):
    """Fails if two done milestones come oldest first."""
    html = milestones_client.get("/milestones").text
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    key_cells = []
    for row in rows:
        tds = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)
        tds = [re.sub(r"<[^>]+>", " ", c).strip() for c in tds]
        if tds:
            key_cells.append(tds[0])
    f1_pos = key_cells.index("F1")
    m4_pos = key_cells.index("M4")
    assert f1_pos < m4_pos, (
        "Done milestone F1 (ended 2026-10-01) should come before M4 (ended 2026-09-25)"
    )


def test_not_started_ordered_by_priority(milestones_client):
    """Fails if a ready milestone with priority 2 comes after one with priority 5."""
    html = milestones_client.get("/milestones").text
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    key_cells = []
    for row in rows:
        tds = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)
        tds = [re.sub(r"<[^>]+>", " ", c).strip() for c in tds]
        if tds:
            key_cells.append(tds[0])
    f3_pos = key_cells.index("F3")
    f5_pos = key_cells.index("F5")
    assert f3_pos < f5_pos, (
        "Not-started milestone F3 (priority 2) should come before F5 (priority 10)"
    )


def test_not_started_follow_the_list_not_their_key(milestones_client, db_path):
    """F9 review: the not started went by key, and F3 before F5 held by chance. F9, first on
    the queue's list, goes before F3 and F5."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_milestone(
            conn, project, "f9", title="F9 milestone", state="idea", status="ready"
        )
        metrics.set_board_order(conn, project, ["f9", "f3", "f5"])
    finally:
        conn.close()
    page = milestones_client.get("/milestones").text
    keys = [
        re.sub(r"<[^>]+>", " ", cells[0]).strip()
        for row in re.findall(r"<tr>(.*?)</tr>", page, re.S)
        if (cells := re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S))
    ]
    assert keys.index("F9") < keys.index("F3") < keys.index("F5")


def test_milestone_with_no_tickets_shows_dashes(milestones_client):
    html = milestones_client.get("/milestones").text
    # Find the F2 row's text
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    f2_row = None
    for row in rows:
        if "F2" in row:
            f2_row = row
            break
    assert f2_row is not None, "F2 row not found"
    assert "–" in f2_row  # dashes for pass rate and other empty fields


def test_milestone_numbers_match_queries(milestones_client):
    html = milestones_client.get("/milestones").text
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    # Find F1 row by exact key cell, not substring.
    f1_row = None
    for row in rows:
        tds = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)
        tds = [re.sub(r"<[^>]+>", " ", c).strip() for c in tds]
        if tds and tds[0] == "F1":
            f1_row = row
            break
    assert f1_row is not None
    assert "3" in f1_row  # 3 merged
    assert "50%" in f1_row  # pass rate as whole percent
    assert "1" in f1_row  # 1 escalation


def test_rate_chart_holds_one_point_per_milestone_oldest_first(milestones_client):
    html = milestones_client.get("/milestones").text
    ch = charts(html)
    assert ch["milestone-rate"] == {
        "labels": ["M4", "F1"],
        "rate": [100.0, 50.0],
    }


def test_escalation_chart_holds_one_point_per_milestone_oldest_first(milestones_client):
    html = milestones_client.get("/milestones").text
    ch = charts(html)
    assert ch["milestone-esc"] == {
        "labels": ["M4", "F1"],
        "count": [0, 1],
    }


def test_dollars_chart_holds_one_point_per_milestone_oldest_first(milestones_client):
    html = milestones_client.get("/milestones").text
    ch = charts(html)
    assert ch["milestone-dollars"] == {
        "labels": ["M4", "F1"],
        "dollars": [2.0, 2.6],
    }


def test_savings_chart_holds_one_point_per_milestone_oldest_first(milestones_client):
    html = milestones_client.get("/milestones").text
    ch = charts(html)
    assert ch["milestone-savings"] == {
        "labels": ["M4", "F1"],
        "savings": [pytest.approx(-1.43), pytest.approx(-2.70)],
    }


def test_page_links_to_milestone_detail(milestones_client):
    html = milestones_client.get("/milestones").text
    assert 'href="/milestones/f1?project=' in html
    assert 'href="/milestones/m4?project=' in html


def test_milestone_f1_cells(milestones_client):
    """Each cell of the F1 row, checked individually against fixture data.

    Harvested panel columns: Key, Title, Code lines, Claude $, Net $, Merged,
    First time, Escalations, Review rounds.
    """
    html = milestones_client.get("/milestones").text
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    f1_row = None
    for row in rows:
        tds = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)
        tds = [re.sub(r"<[^>]+>", " ", c).strip() for c in tds]
        if tds and tds[0] == "F1":
            f1_row = row
            break
    assert f1_row is not None, "F1 row not found"
    cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", f1_row, re.S)
    cells = [re.sub(r"<[^>]+>", " ", c).strip() for c in cells]
    assert cells[0] == "F1"  # key cell
    assert "The factory" in cells[1]  # title
    assert "3" in cells[5]  # merged = 3 (all tickets have commits)
    assert "50%" in cells[6]  # pass rate as whole percent
    assert cells[7] == "1"  # escalations
    assert cells[8] == "1"  # review rounds
    assert "$7.8" in cells[3]  # claude dollars
    assert "-$2.7" in cells[4]  # net savings


def test_code_lines_column_shows_each_milestone_s_net(milestones_client, db_path):
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for key, added, removed in (("f1", 92, 13), ("m4", 5, 45)):
            metrics.upsert_ticket(
                conn,
                project,
                f"{key}-09-lines",
                milestone_id=metrics.upsert_milestone(conn, project, key),
                code_added=added,
                code_removed=removed,
            )
    finally:
        conn.close()
    html = milestones_client.get("/milestones").text
    # Harvested panel: Key, Title, Code lines, Claude $, Net $, Merged,
    # First time, Escalations, Review rounds
    assert '<th class="num">Code lines</th><th class="num">Claude $</th>' in html
    # F1 and M4 are in the harvested panel (Key, Title, Code lines, Claude $,
    # Net $, Merged, First time, Escalations, Review rounds)
    for key, shown in (("F1", "+79"), ("M4", "−40")):
        cells, row = _row_cells(html, key)
        assert cells[2] == shown
        assert f'<td class="num">{shown}</td>' in row
    # F2 is in the not-harvested panel (Status after Title, then the same columns)
    cells, row = _row_cells(html, "F2")
    assert cells[3] == "–"


COLUMNS = [
    "Card",
    "Title",
    "Code lines",
    "Claude $",
    "Net $",
    "Merged",
    "First time",
    "Escalations",
    "Review rounds",
]


def test_both_tables_put_code_lines_and_dollars_after_the_title(milestones_client):
    html = milestones_client.get("/milestones").text
    heads = [
        re.findall(r"<th[^>]*>(.*?)</th>", head)
        for head in re.findall(r"<thead>(.*?)</thead>", html, re.S)
    ]
    assert heads == [COLUMNS, [*COLUMNS[:2], "Status", *COLUMNS[2:]]]


@pytest.mark.parametrize(
    ("width", "shown"), [(390, COLUMNS[:4]), (1280, COLUMNS)], ids=["phone", "display"]
)
def test_harvested_columns_by_screen_width(page, milestones_client, db_path, width, shown):
    title = "A friend can install Softfield and use it on any project of their own."
    assert len(title) == 70
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_milestone(conn, project, "f1", title=title)
    finally:
        conn.close()
    page.set_viewport_size({"width": width, "height": 800})
    open_page(page, milestones_client, "/milestones", origin="http://192.168.1.20:8765")
    table = page.locator("#milestones table")
    table.wait_for(state="visible", timeout=5000)
    assert title in table.inner_text()
    heads = table.locator("th")
    visible = [
        heads.nth(i).text_content() for i in range(heads.count()) if heads.nth(i).is_visible()
    ]
    assert visible == shown
    # A row's cells give way with their headings
    cells = table.locator("tbody tr").first.locator("td")
    assert sum(cells.nth(i).is_visible() for i in range(cells.count())) == len(shown)
    if width == 390:
        assert table.evaluate("el => el.parentElement.scrollWidth <= el.parentElement.clientWidth")
        assert page.evaluate("document.documentElement.scrollWidth") <= width


def test_milestone_f2_cells(milestones_client):
    """Each cell of the F2 row, checked individually."""
    html = milestones_client.get("/milestones").text
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    f2_row = None
    for row in rows:
        tds = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)
        tds = [re.sub(r"<[^>]+>", " ", c).strip() for c in tds]
        if tds and tds[0] == "F2":
            f2_row = row
            break
    assert f2_row is not None, "F2 row not found"
    cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", f2_row, re.S)
    cells = [re.sub(r"<[^>]+>", " ", c).strip() for c in cells]
    assert cells[0] == "F2"  # key cell
    assert "in progress" in cells[2]  # status must show in progress


def _cards(db_path) -> None:
    """F2 building, F10 an idea, F1 done; M4 has no card."""
    from runner import metrics
    from tests.factory_dashboard.conftest import PROJECT

    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[0]
        cards = (("f2", "building"), ("f10", "idea"), ("f1", "done"))
        for key, state in cards:
            metrics.upsert_milestone(conn, project, key, state=state)
    finally:
        conn.close()


def _row_cells(html: str, key: str) -> tuple[list[str], str]:
    """A milestone row's cells as text, and its HTML."""
    for row in re.findall(r"<tr>(.*?)</tr>", html, re.S):
        cells = [re.sub(r"<[^>]+>", " ", c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        cells = [" ".join(c.split()) for c in cells]
        if cells and cells[0] == key:
            return cells, row
    raise AssertionError(f"no row {key}")


def test_the_list_has_no_priority_column_and_no_arrows(milestones_client, db_path):
    """F15 D8: the board is the one place to reorder; F222 D6: no Priority column either."""
    _cards(db_path)
    html = milestones_client.get("/milestones").text
    assert "Priority" not in html and '"priority"' not in html
    assert "move-button" not in html
    # Harvested panel: last cell is Review rounds (a number).
    for key in ("F1", "M4"):
        cells, row = _row_cells(html, key)
        assert cells[-1].isdigit() or cells[-1].lstrip("-").isdigit(), key
        assert "<button" not in row and "hx-post" not in row, key
    # Not-harvested panel: the same columns, with Status after Title.
    for key in ("F2", "F10"):
        cells, row = _row_cells(html, key)
        assert cells[4].startswith("$"), key  # Claude $
        assert cells[-1].isdigit(), key  # Review rounds
        assert "<button" not in row and "hx-post" not in row, key
    # the other columns are as they were (F1 in harvested panel:
    # Key, Title, Code lines, Claude $)
    f1_cells = _row_cells(html, "F1")[0]
    assert f1_cells[0] == "F1"
    assert f1_cells[1] == "The factory measures itself"
    words = " ".join(re.sub(r"<[^>]+>", " ", html).split())
    assert "priority" not in words.lower() and not re.search(r"\bP\d+\b", words)


def test_cards_not_started_follow_the_queue_s_list(milestones_client, db_path):
    """F222 D5: not started, in the list's order, whatever their keys say."""
    _cards(db_path)
    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[0]
        metrics.upsert_milestone(conn, project, "f11", state="idea")
        metrics.upsert_milestone(conn, project, "f12", state="idea")
    finally:
        conn.close()

    def shown() -> list[str]:
        html = milestones_client.get("/milestones").text
        keys = re.findall(r'<td class="id"><a href="/milestones/([a-z0-9-]+)', html)
        return [k for k in keys if k in ("f11", "f12")]

    assert shown() == ["f11", "f12"]  # unlisted: by key
    _list(db_path, ["f12", "f11"])
    assert shown() == ["f12", "f11"]


def test_an_empty_milestone_with_no_state_and_no_tickets_is_not_in_the_list(db_path):
    """D3: a row with neither state nor tickets is left out of the milestones list."""
    from factory_dashboard.milestones import milestone_rows

    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[0]
        metrics.upsert_milestone(conn, project, "f99-empty")
    finally:
        conn.close()
    harvested, not_harvested = milestone_rows(metrics.open_db(db_path), PROJECT)
    keys = {r.key for r in harvested + not_harvested}
    assert "f99-empty" not in keys
    assert keys  # the project's other milestones still show


def test_an_empty_milestone_with_no_state_but_with_status_is_not_in_the_list(db_path):
    """The bug: a row with no state, a non-null status, and no tickets still appeared."""
    from factory_dashboard.milestones import milestone_rows

    conn = metrics.open_db(db_path)
    try:
        project = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[0]
        metrics.upsert_milestone(conn, project, "f98-empty", status="in progress")
    finally:
        conn.close()
    harvested, not_harvested = milestone_rows(metrics.open_db(db_path), PROJECT)
    keys = {r.key for r in harvested + not_harvested}
    assert "f98-empty" not in keys
    assert keys  # the project's other milestones still show


def _list(db_path, keys: list[str]) -> None:
    """The queue's list, as the runner copies it to ``board_order`` (F222 D5)."""
    conn = metrics.open_db(db_path)
    try:
        metrics.set_board_order(conn, metrics.upsert_project(conn, PROJECT), keys)
    finally:
        conn.close()


def test_get_milestones_calls_trends_once(milestones_client, monkeypatch):
    """One GET /milestones calls queries.trends exactly once."""
    call_count = 0

    from factory_dashboard.queries import trends as real_trends

    def counting_trends(conn, project):
        nonlocal call_count
        call_count += 1
        return real_trends(conn, project)

    monkeypatch.setattr(
        "factory_dashboard.milestones.queries.trends",
        counting_trends,
    )
    milestones_client.get("/milestones")
    assert call_count == 1


def test_a_built_milestone_row_shows_the_planted_to_build_tag(milestones_client, db_path):
    """F368 D3: a milestone whose card is in built_cards has the card-built tag before its
    title in the Milestones list; other rows have none."""

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        _say_planted_to_build(conn, project, "f1")
        _say_planted_to_build(conn, project, "f2")
    finally:
        conn.close()

    page = milestones_client.get("/milestones").text

    # f1 is built: its title cell starts with the card-built tag
    f1_cells, _f1_row = _row_cells(page, "F1")
    f1_title = f1_cells[1] if len(f1_cells) > 1 else ""
    assert "planted to build" in f1_title, (
        "built milestone should have planted to build text in title cell"
    )

    # f2 is built: tag appears before the milestone title text in the title cell
    f2_cells, _f2_row = _row_cells(page, "F2")
    f2_title = f2_cells[1] if len(f2_cells) > 1 else ""
    assert "planted to build" in f2_title, (
        "built milestone should have planted to build text in title cell"
    )
    title_start = f2_title.find("The factory reviews itself")
    assert title_start > 0, "title text not found in title cell"
    assert f2_title.index("planted to build") < title_start, (
        "card-built tag must appear before the milestone title in the title cell"
    )

    # f10 is not built: no card-built tag
    f10_cells, _f10_row = _row_cells(page, "F10")
    f10_title = f10_cells[1] if len(f10_cells) > 1 else ""
    assert "planted to build" not in f10_title, (
        "non-built milestone should not have card-built class in title cell"
    )


def test_a_non_built_milestone_row_has_no_planted_to_build_tag(milestones_client):
    """F368 D3: a non-built milestone row has no card-built tag in the Milestones list."""
    page = milestones_client.get("/milestones").text
    rows = re.findall(r"<tr>(.*?)</tr>", page, re.S)
    for row in rows:
        tds = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)
        if tds and "F1" in tds[0]:
            assert 'class="card-built"' not in row, (
                "non-built milestone should not have card-built class"
            )


def test_table_shows_short_key_for_long_milestone(milestones_client, db_path):
    """F440-08: the table's first column reads F314 for f314-if-copilot-has-pacing-logic-it."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_milestone(
            conn,
            project,
            "f314-if-copilot-has-pacing-logic-it",
            title="Copilot's month",
            status="done",
            ended="2026-10-01T10:00:00+02:00",
        )
    finally:
        conn.close()
    page = milestones_client.get("/milestones").text
    # The short key F314 appears in the table, not the full key
    assert ">F314</a>" in page
    # The full key should not appear in the first column
    first_col = page.split('class="id">')[1].split("</td>")[0]
    assert "f314-if-copilot-has-pacing-logic-it" not in first_col


def test_table_shows_short_key_for_m4(milestones_client):
    """F440-08: the table's first column reads M4 for m4."""
    page = milestones_client.get("/milestones").text
    assert ">M4</a>" in page


def test_table_link_unchanged(milestones_client):
    """F440-08: the link still goes to the whole key."""
    page = milestones_client.get("/milestones").text
    assert 'href="/milestones/f1?project=' in page
    assert 'href="/milestones/m4?project=' in page


def test_charts_labels_are_short_keys(milestones_client):
    """F440-08: the four charts' labels are the same short keys."""
    html = milestones_client.get("/milestones").text
    ch = charts(html)
    for chart_name in ("milestone-rate", "milestone-esc", "milestone-dollars", "milestone-savings"):
        chart_data = cast(dict[str, Any], ch[chart_name])
        assert chart_data["labels"] == ["M4", "F1"], (
            f"chart {chart_name} labels should be short keys ['M4', 'F1']"
        )


def test_pass_rate_is_whole_percent(milestones_client):
    """F440-08: the pass rate is a whole percent under the heading First time."""
    html = milestones_client.get("/milestones").text
    assert "First time" in html
    assert "50%" in html
    assert "50.0%" not in html


def test_page_plate_opens_the_page(milestones_client):
    """F440-08: the page plate opens the page."""
    html = milestones_client.get("/milestones").text
    assert 'class="page-plate"' in html
    assert ">Milestones</h1>" in html


def test_milestones_panel_has_no_heading(milestones_client):
    """F440-08: the table's panel has no heading of its own (the harvested panel has an h3)."""
    html = milestones_client.get("/milestones").text
    milestones_section = re.search(r'<section id="milestones"[^>]*>(.*?)</section>', html, re.S)
    assert milestones_section is not None
    section_content = milestones_section.group(1)
    assert "<h2>" not in section_content


def test_harvested_panel_is_first_with_count(milestones_client):
    """The first panel is 'Harvested' with a count heading."""
    html = milestones_client.get("/milestones").text
    # The harvested panel's h3 shows the count
    assert "Harvested" in html
    count_match = re.search(r"<h3>Harvested[^<]*</h3>", html)
    assert count_match is not None
    heading = count_match.group(0)
    # Should contain "2 latest of 2" (F1 and M4 are done)
    assert "latest of" in heading


def test_harvested_panel_has_no_status_column(milestones_client):
    """The harvested table has no Status column."""
    html = milestones_client.get("/milestones").text
    # Find the harvested panel's table headers
    harvested_section = re.search(r'<section id="milestones"[^>]*>(.*?)</section>', html, re.S)
    assert harvested_section is not None
    harvested_content = harvested_section.group(1)
    # The first <thead> in the harvested section should not have a Status column
    thead = re.search(r"<thead>(.*?)</thead>", harvested_content, re.S)
    assert thead is not None
    assert "Status" not in thead.group(1)


def test_not_harvested_fold_is_closed_with_count(milestones_client):
    """The not-harvested panel is a closed <details> fold with a count."""
    html = milestones_client.get("/milestones").text
    # Should have a <details> element with "Not harvested" in the summary
    summary_match = re.search(
        r"<details[^>]*>.*?<summary>(Not harvested[^<]*)</summary>", html, re.S
    )
    assert summary_match is not None, "Not-harvested details panel not found"
    assert "Not harvested" in summary_match.group(1)
    # Should contain a count separator
    assert "·" in summary_match.group(1)


def test_charts_come_after_both_panels(milestones_client):
    """The four trend charts come after both panels."""
    html = milestones_client.get("/milestones").text
    # Find positions of harvested section and first chart
    milestones_pos = html.find('id="milestones"')
    rate_pos = html.find('id="rate"')
    assert milestones_pos >= 0
    assert rate_pos >= 0
    assert rate_pos > milestones_pos, "Charts should come after milestones panels"


def test_no_show_all_link_with_fewer_than_30_harvested(milestones_client):
    """With 30 or fewer harvested milestones, there is no 'Show all' link."""
    html = milestones_client.get("/milestones").text
    assert "Show all" not in html


def test_harvested_milestones_are_latest_first(milestones_client):
    """Harvested milestones are ordered by end date, latest first."""
    html = milestones_client.get("/milestones").text
    rows = re.findall(r"<tr>(.*?)</tr>", html, re.S)
    key_cells = []
    for row in rows:
        tds = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)
        tds = [re.sub(r"<[^>]+>", " ", c).strip() for c in tds]
        if tds and tds[0] in ("F1", "M4"):
            key_cells.append(tds[0])
    f1_pos = key_cells.index("F1")
    m4_pos = key_cells.index("M4")
    assert f1_pos < m4_pos, "F1 (ended 2026-10-01) should come before M4 (ended 2026-09-25)"


def test_all_milestones_shown_when_all_param(milestones_client, db_path):
    """With all=1, all milestones are shown (not split into panels)."""
    # First add more done milestones to test the split
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for i in range(35):
            metrics.upsert_milestone(
                conn,
                project,
                f"f5{i:02d}",
                title=f"Test milestone {i}",
                status="done",
                ended=f"2026-10-{(i % 28) + 1:02d}T10:00:00+02:00",
            )
    finally:
        conn.close()
    # Without all=1: only harvested panel (up to 30)
    html_no_all = milestones_client.get("/milestones").text
    # With all=1: all milestones in a single table
    html_all = milestones_client.get("/milestones?all=1").text
    # Both should have milestone data
    assert "Test milestone" in html_all
    # The all=1 page should have more milestone rows
    rows_no_all = re.findall(r"<tr>(.*?)</tr>", html_no_all, re.S)
    rows_all = re.findall(r"<tr>(.*?)</tr>", html_all, re.S)
    assert len(rows_all) > len(rows_no_all)
