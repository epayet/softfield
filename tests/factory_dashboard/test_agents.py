"""Tests for the Agents page (/agents): efficiency, roles table, ratings."""

import json
import re
import sqlite3
from itertools import pairwise
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from factory_dashboard.agents import efficiency
from runner import metrics
from tests.factory_dashboard.conftest import (
    CLAUDE_TOKENS,
    LOCAL,
    NOW,
    OPUS,
    PROJECT,
    SONNET,
    SONNET_45,
    SONNET_46,
    _job,
    open_page,
    token_colour,
)

CHARTS_JS = Path(__file__).parents[2] / "factory_dashboard" / "static" / "charts.js"
LAN = "http://192.168.1.20:8765"
DISPLAY = {"width": 1280, "height": 800}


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


def charts(html: str) -> dict[str, object]:
    """Each chart's kind and its JSON data block (f1 D5)."""
    found = re.findall(
        r'<div[^>]*data-chart="([a-z-]+)"[^>]*></div>\s*'
        r'<script type="application/json">(.*?)</script>',
        html,
        re.S,
    )
    return {kind: json.loads(data) for kind, data in found}


def test_efficiency_numbers_for_fixture_local_agent(serve):
    html = serve(live=False).get("/agents").text
    [row] = [r for r in efficiency_rows(html) if r[0] == LOCAL]
    # jobs, merged, first time, tries, minutes and tokens a merge, to the lead, gate, spent
    assert row[1:] == ["5", "2", "67%", "2.5", "25.0", "288k", "33%", "–", "$0.00"]


def test_agents_roles_table_has_cell_per_pair(client):
    html = client.get("/agents").text
    roles = section(html, "roles")
    assert LOCAL in roles
    assert OPUS in roles
    assert SONNET in roles
    assert "developer" in roles
    assert "checkpoint" in roles
    assert "review" in roles


def test_no_ratings_and_no_replays_draw_no_panel(serve):
    html = serve(live=False).get("/agents").text
    assert 'id="ratings"' not in html
    assert 'id="eligibility"' not in html
    for gone in ("Ratings start after", "softfield bench --review", "[roles]", "ADR 32", "None"):
        assert gone not in html


def write_ratings(conn: sqlite3.Connection) -> None:
    """Two rating changes for the local agent, for the agents page chart test."""
    project = metrics.upsert_project(conn, PROJECT)
    f1 = metrics.upsert_milestone(conn, project, "f1")
    ticket = metrics.upsert_ticket(
        conn, project, "f1-01-first", milestone_id=f1, kind="developer", state="done"
    )
    metrics.add_rating_change(
        conn, LOCAL, "coding", 4.0, 4.5, at="2026-09-30T11:00:00+02:00", ticket_id=ticket
    )
    metrics.add_rating_change(
        conn, LOCAL, "reviewing", 3.5, 4.0, at="2026-09-30T12:00:00+02:00", ticket_id=ticket
    )


@pytest.fixture
def rating_client(db_path: Path) -> TestClient:
    """A client over the fixture plus two rating changes."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = metrics.open_db(db_path)
    try:
        write_ratings(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_rating_chart_json_with_two_changes(rating_client):
    html = rating_client.get("/agents").text
    c = charts(html)
    assert "rating" in c
    data = c["rating"]
    assert len(data["labels"]) == 2  # type: ignore[index]
    assert len(data["agents"]) == 2  # type: ignore[index]
    assert len(data["skills"]) == 2  # type: ignore[index]
    assert len(data["scores"]) == 2  # type: ignore[index]
    assert data["agents"][0] == LOCAL  # type: ignore[index]
    assert data["skills"][0] == "coding"  # type: ignore[index]
    assert data["scores"][0] == 4.5  # type: ignore[index]


def test_claude_sonnet_shows_dashes_for_per_merge(serve):
    html = serve(live=False).get("/agents").text
    [row] = [r for r in efficiency_rows(html) if r[0] == SONNET]
    # jobs=1, merged=0, so the three per-merge cells are dashes
    assert row[1] == "1"
    assert row[4:7] == ["–", "–", "–"]


def test_milestone_filter_filters_every_query(serve):
    """``/agents?milestone=f1`` answers 200; m4-01-old drops from the local row."""
    resp = serve(live=False).get("/agents?milestone=f1")
    assert resp.status_code == 200
    html = resp.text
    [row] = [r for r in efficiency_rows(html) if r[0] == LOCAL]
    # m4-01-old job drops out: jobs=4 (was 5), merged=1 (was 2)
    assert row[1:3] == ["4", "1"]


def test_milestone_filter_limits_roles_and_ratings(db_path: Path) -> None:
    """f439-03 D3: the milestone filter reaches the roles table and the ratings chart like it
    reaches the other two: with one, each holds only that milestone's jobs and its tickets'
    ratings; without one, both hold the whole project's."""
    from factory_dashboard.agents import agents_roles, rating_data
    from runner import metrics

    agent = "filter-agent"
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, "filtercheck")
        f1 = metrics.upsert_milestone(conn, project, "f1")
        m4 = metrics.upsert_milestone(conn, project, "m4")
        run = metrics.upsert_run(conn, project, "r-filter")
        t_f1 = metrics.upsert_ticket(
            conn, project, "f1-01-x", milestone_id=f1, kind="developer", state="done"
        )
        t_m4 = metrics.upsert_ticket(
            conn, project, "m4-01-x", milestone_id=m4, kind="developer", state="done"
        )
        _job(conn, run, f1, t_f1, "developer", agent, 1, "passed")
        _job(conn, run, f1, t_f1, "review", agent, 1, "passed")
        _job(conn, run, m4, t_m4, "developer", agent, 1, "passed")
        metrics.add_rating_change(
            conn, agent, "coding", 4.0, 4.5, at="2026-09-30T11:00:00+02:00", ticket_id=t_f1
        )
        metrics.add_rating_change(
            conn, agent, "coding", 3.0, 3.5, at="2026-09-30T12:00:00+02:00", ticket_id=t_m4
        )

        # With the milestone: only that milestone's jobs and ratings.
        names, roles, counts = agents_roles(conn, "filtercheck", milestone="f1")
        assert names == [agent]
        assert roles == ("developer", "review")
        assert counts == {agent: {"developer": 1, "review": 1}}
        ratings = rating_data(conn, "filtercheck", milestone="f1")
        assert ratings["labels"] == ["2026-09-30T11:00:00+02:00"]
        assert ratings["agents"] == [agent]
        assert ratings["skills"] == ["coding"]
        assert ratings["scores"] == [4.5]

        # Without one: the whole project's.
        names, roles, counts = agents_roles(conn, "filtercheck")
        assert names == [agent]
        assert roles == ("developer", "review")
        assert counts == {agent: {"developer": 2, "review": 1}}
        ratings = rating_data(conn, "filtercheck")
        assert ratings["labels"] == ["2026-09-30T11:00:00+02:00", "2026-09-30T12:00:00+02:00"]
        assert ratings["scores"] == [4.5, 3.5]
    finally:
        conn.close()


def efficiency_rows(html: str) -> list[list[str]]:
    """The efficiency table's rows, each a list of its cells' text."""
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", section_raw(html, "efficiency"), re.S)
    cells = [re.findall(r"<td[^>]*>(.*?)</td>", row, re.S) for row in rows]
    return [[" ".join(re.sub(r"<[^>]+>|&nbsp;|↳", " ", c).split()) for c in r] for r in cells if r]


def test_a_ticket_merged_after_three_attempts_is_one_merge(serve, db_path):
    """f2 review: `merged` counted the jobs on merged tickets, so three attempts at one ticket
    read as three merges and 1.0 attempts per merge."""
    from runner import metrics
    from tests.factory_dashboard.conftest import PROJECT, _job

    client = serve(live=False)
    agent = "ollama-gpt-oss-120b"
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f2 = metrics.upsert_milestone(conn, project, "f2")
        run = metrics.upsert_run(conn, project, "20261002-120000", command="milestone f2")
        ticket = metrics.upsert_ticket(
            conn, project, "f2-06-x", milestone_id=f2, kind="developer", merged_by=agent
        )
        for attempt, outcome in ((1, "failed"), (2, "failed"), (3, "passed")):
            _job(conn, run, f2, ticket, "developer", agent, attempt, outcome)
    finally:
        conn.close()
    [row] = [r for r in efficiency_rows(client.get("/agents").text) if r[0] == agent]
    # jobs, merged, first-attempt pass, attempts per merge
    assert row[1:5] == ["3", "1", "0%", "3.0"]


def test_the_table_has_plain_headings(client):
    headers = re.findall(
        r"<th[^>]*>([^<]+)</th>", section_raw(client.get("/agents").text, "efficiency")
    )
    assert headers[:10] == [
        "Agent",
        "Jobs",
        "Merged",
        "First time",
        "Tries a merge",
        "Minutes a merge",
        "Tokens a merge",
        "Went to the lead",
        "Fails most on",
        "Spent",
    ]


def test_tries_a_merge_leaves_lead_merges_out_and_tokens_are_short(serve, db_path):
    """f440 D5: 1 developer ticket merged in 3 tries and 5 lead tickets is 3.0 tries a merge;
    the lead jobs' tokens don't count."""
    client = serve(live=False)
    agent = "ollama-gpt-oss-120b"
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f2 = metrics.upsert_milestone(conn, project, "f2")
        run = metrics.upsert_run(conn, project, "20261002-120000", command="milestone f2")
        dev = metrics.upsert_ticket(
            conn, project, "f2-06-x", milestone_id=f2, kind="developer", merged_by=agent
        )
        for attempt, outcome in ((1, "failed"), (2, "failed"), (3, "passed")):
            _job(conn, run, f2, dev, "developer", agent, attempt, outcome, tokens_in=1_866_667)
        for n in range(5):
            lead = metrics.upsert_ticket(
                conn, project, f"f2-1{n}-x", milestone_id=f2, kind="lead", merged_by=agent
            )
            _job(conn, run, f2, lead, "lead-ticket", agent, 1, "passed", tokens_in=9_000_000)
    finally:
        conn.close()
    [row] = [r for r in efficiency_rows(client.get("/agents").text) if r[0] == agent]
    assert row[2] == "6"
    assert row[4] == "3.0"
    assert row[6] == "5.6M"


def test_agents_with_no_job_in_30_days_are_folded_away(db_path: Path) -> None:
    from datetime import timedelta

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(conn, project, "r-old")
        job = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f1,
            role="planner",
            agent="ollama-old",
            attempt=1,
            started="2026-08-01T10:00:00+02:00",
        )
        metrics.finish_job(conn, job, ended="2026-08-01T10:10:00+02:00", outcome="passed")
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    client = TestClient(app, base_url="http://127.0.0.1:8765")

    app.dependency_overrides[get_now] = lambda: NOW
    html = client.get("/agents").text
    eff = section_raw(html, "efficiency")
    main, fold = eff.split('<details class="fold unused">')
    assert "ollama-old" not in main
    assert "ollama-old" in fold
    assert "1 agent with no work in 30 days, replays aside" in fold
    roles = section(html, "roles")
    assert "ollama-old" not in roles
    assert "planner" not in roles
    at_work = len([r for r in efficiency_rows(html) if " · " not in r[0]]) - 1
    assert f"<b>{at_work}</b><span>at work this month</span>" in html

    # Within 30 days of its job, it is at work like the others, and there is no such fold.
    app.dependency_overrides[get_now] = lambda: NOW - timedelta(days=40)
    assert 'class="fold unused"' not in client.get("/agents").text


def test_an_agent_that_only_replayed_tickets_is_folded_away(serve, db_path):
    """F440 review: a bench tries many agents out, and none of them is at work for it."""
    client = serve(live=False)
    before = plates(client.get("/agents").text)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(conn, project, "bench-20261001-080000", command="bench")
        _job(conn, run, f1, None, "bench", "pi-qwen4", 1, "passed")
        _job(conn, run, f1, None, "bench", LOCAL, 2, "passed")
    finally:
        conn.close()
    html = client.get("/agents").text
    assert list(plates(html)) == list(before)  # LOCAL, which has work too, stays
    main, fold = section_raw(html, "efficiency").split('<details class="fold unused">')
    assert "pi-qwen4" in fold and "pi-qwen4" not in main
    assert "pi-qwen4" not in section(html, "roles")
    assert f"<b>{len(before)}</b><span>at work this month</span>" in html


def test_a_job_the_owner_stopped_is_no_attempt_but_its_minutes_count(tmp_path: Path) -> None:
    """f420 D6: the efficiency row counts the attempt that went on, and the time of both."""
    conn = metrics.open_db(tmp_path / "stopped.sqlite")
    project = metrics.upsert_project(conn, PROJECT)
    f2 = metrics.upsert_milestone(conn, project, "f2")
    run = metrics.upsert_run(conn, project, "r")
    agent = "local-qwen"
    merged = metrics.upsert_ticket(
        conn, project, "f2-01", milestone_id=f2, kind="developer", merged_by=agent
    )
    only = metrics.upsert_ticket(conn, project, "f2-02", milestone_id=f2, kind="developer")
    _job(conn, run, f2, merged, "developer", agent, 1, "failed", note="paused by you")
    _job(conn, run, f2, merged, "developer", agent, 1, "passed")
    _job(conn, run, f2, only, "developer", agent, 1, "failed", note="paused by you")
    [row] = efficiency(conn, PROJECT)
    conn.close()
    assert (row.jobs, row.attempt_tickets) == (3, 1)
    assert (row.first_attempt_pass, row.attempts_per_merge) == (100, 1.0)
    assert row.minutes_per_merge == 30.0


def write_models(conn: sqlite3.Connection) -> None:
    """On top of ``write_fixture``, f1 checkpoints by ``SONNET`` on two models: one on
    ``SONNET_45`` ($0.50), two on ``SONNET_46`` ($0.40 each), and one whose model is ``''``
    ($0.20), counted with the fixture's checkpoint that has none ($0.30)."""
    project = metrics.upsert_project(conn, PROJECT)
    f1 = metrics.upsert_milestone(conn, project, "f1")
    run = metrics.upsert_run(conn, project, "20261001-090000", command="milestone f1")
    for attempt, model, cost in (
        (1, SONNET_45, 0.5),
        (2, SONNET_46, 0.4),
        (3, SONNET_46, 0.4),
        (4, "", 0.2),
    ):
        _job(
            conn,
            run,
            f1,
            None,
            "checkpoint",
            SONNET,
            attempt,
            "passed",
            model=model,
            cost_usd=cost,
            **CLAUDE_TOKENS,
        )


@pytest.fixture
def models_client(db_path: Path) -> TestClient:
    """A client over the fixture plus ``write_models``'s rows."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = metrics.open_db(db_path)
    try:
        write_models(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_agent_on_two_models_gets_a_row_per_model(models_client):
    """f2-07: claude-sonnet's own row totals its 5 jobs, then one row per model; NULL and ''
    are one "not recorded" group."""
    rows = efficiency_rows(models_client.get("/agents").text)
    names = [r[0] for r in rows]
    assert names.count(SONNET) == 1
    sonnet = {r[0]: (r[1], r[-1]) for r in rows if r[0].startswith(SONNET)}
    assert sonnet == {
        SONNET: ("5", "$1.80"),
        f"{SONNET} · before 2 Oct (model not recorded)": ("2", "$0.50"),
        f"{SONNET} · {SONNET_45}": ("1", "$0.50"),
        f"{SONNET} · {SONNET_46}": ("2", "$0.80"),
    }
    html = models_client.get("/agents").text
    assert '<details class="fold by-model">\n    <summary>By model</summary>' in html


def test_agent_on_one_model_gets_no_model_rows(models_client):
    """Only claude-sonnet's three model rows appear, none for the local agent or Opus."""
    eff = section_raw(models_client.get("/agents").text, "efficiency")
    assert eff.count('<tr class="model">') == 3


def test_default_fixture_has_no_model_rows(serve):
    eff = section_raw(serve(live=False).get("/agents").text, "efficiency")
    assert '<tr class="model">' not in eff


def test_rating_chart_has_one_series_per_agent(rating_client):
    """The rating chart has one series per agent, named by the agent."""
    html = rating_client.get("/agents").text
    c = charts(html)
    assert "rating" in c
    data = c["rating"]
    # Both points present
    assert len(data["scores"]) == 2  # type: ignore[index]
    # One series per agent (the JS draws one series per unique agent)
    unique_agents = len(set(data["agents"]))  # type: ignore[index]
    assert unique_agents == 1
    assert LOCAL in data["agents"]  # type: ignore[index]


def test_work_kind_returns_pages_when_any_page_file():
    from factory_dashboard.agents import work_kind

    assert work_kind(["a.html"]) == "Pages"
    assert work_kind(["a.css"]) == "Pages"
    assert work_kind(["a.js"]) == "Pages"
    assert work_kind(["a.py", "b.html"]) == "Pages"
    assert work_kind(["templates/x.html", "a.py"]) == "Pages"


def test_work_kind_returns_code_no_pages_when_no_page_files():
    from factory_dashboard.agents import work_kind

    assert work_kind(["a.py"]) == "Code, no pages"
    assert work_kind(["a.md"]) == "Code, no pages"
    assert work_kind(["a.py", "b.md"]) == "Code, no pages"


def test_work_kind_returns_code_no_pages_when_none():
    from factory_dashboard.agents import work_kind

    assert work_kind(None) == "Code, no pages"
    assert work_kind([]) == "Code, no pages"


def test_by_kind_bay_section_exists_on_page(serve):
    """The by-kind bay section appears on the Agents page."""
    html = serve(live=False).get("/agents").text
    assert 'id="by-kind"' in html


def test_by_kind_data_with_merged_first_attempt_is_one(serve, db_path):
    """A ticket merged at the first attempt scores 1.0."""
    from factory_dashboard.agents import by_kind_data
    from runner import metrics

    conn = metrics.open_db(db_path)
    project = metrics.upsert_project(conn, "coucou")
    f1 = metrics.upsert_milestone(conn, project, "f1")
    ticket = metrics.upsert_ticket(
        conn,
        project,
        "f1-99-pages",
        milestone_id=f1,
        kind="developer",
        state="done",
        difficulty=4,
        files=["a.html", "b.py"],
    )
    metrics.add_rating_change(
        conn,
        LOCAL,
        "coding",
        5.0,
        5.5,
        at="2026-09-30T12:00:00+02:00",
        ticket_id=ticket,
        result="merged at the first attempt",
    )
    data = by_kind_data(conn, "coucou")
    rows = data["rows"]
    assert len(rows) == 1
    assert rows[0]["tickets"] == 1
    assert rows[0]["score"] == 100  # 1.0 * 100
    assert rows[0]["few"] is True
    conn.close()


def test_by_kind_data_merged_later_scores_half(serve, db_path):
    """Merged later scores 0.5."""
    from factory_dashboard.agents import by_kind_data
    from runner import metrics

    conn = metrics.open_db(db_path)
    project = metrics.upsert_project(conn, "coucou")
    f1 = metrics.upsert_milestone(conn, project, "f1")
    ticket = metrics.upsert_ticket(
        conn,
        project,
        "f1-98-code",
        milestone_id=f1,
        kind="developer",
        state="done",
        difficulty=4,
        files=["a.py"],
    )
    metrics.add_rating_change(
        conn,
        LOCAL,
        "coding",
        5.0,
        5.5,
        at="2026-09-30T12:00:00+02:00",
        ticket_id=ticket,
        result="merged later",
    )
    data = by_kind_data(conn, "coucou")
    rows = data["rows"]
    assert len(rows) == 1
    assert rows[0]["score"] == 50  # 0.5 * 100
    conn.close()


def test_by_kind_data_not_merged_scores_zero(serve, db_path):
    """Not merged scores 0."""
    from factory_dashboard.agents import by_kind_data
    from runner import metrics

    conn = metrics.open_db(db_path)
    project = metrics.upsert_project(conn, "coucou")
    f1 = metrics.upsert_milestone(conn, project, "f1")
    ticket = metrics.upsert_ticket(
        conn,
        project,
        "f1-97-not",
        milestone_id=f1,
        kind="developer",
        state="done",
        difficulty=4,
        files=["a.py"],
    )
    metrics.add_rating_change(
        conn,
        LOCAL,
        "coding",
        5.0,
        4.5,
        at="2026-09-30T12:00:00+02:00",
        ticket_id=ticket,
        result="not merged",
    )
    data = by_kind_data(conn, "coucou")
    rows = data["rows"]
    assert len(rows) == 1
    assert rows[0]["score"] == 0
    conn.close()


def test_by_kind_data_excludes_bench_games(serve, db_path):
    """Bench games (result starting 'bench ') are not counted."""
    from factory_dashboard.agents import by_kind_data
    from runner import metrics

    conn = metrics.open_db(db_path)
    project = metrics.upsert_project(conn, "coucou")
    f1 = metrics.upsert_milestone(conn, project, "f1")
    ticket = metrics.upsert_ticket(
        conn,
        project,
        "f1-96-bench",
        milestone_id=f1,
        kind="developer",
        state="done",
        difficulty=4,
        files=["a.py"],
    )
    metrics.add_rating_change(
        conn,
        LOCAL,
        "coding",
        5.0,
        5.5,
        at="2026-09-30T12:00:00+02:00",
        ticket_id=ticket,
        result="bench passed at the first attempt",
    )
    data = by_kind_data(conn, "coucou")
    rows = data["rows"]
    assert len(rows) == 0
    conn.close()


def test_by_kind_data_excludes_finding_penalties(serve, db_path):
    """Finding penalties (result starting 'finding ') are not counted."""
    from factory_dashboard.agents import by_kind_data
    from runner import metrics

    conn = metrics.open_db(db_path)
    project = metrics.upsert_project(conn, "coucou")
    f1 = metrics.upsert_milestone(conn, project, "f1")
    ticket = metrics.upsert_ticket(
        conn,
        project,
        "f1-95-finding",
        milestone_id=f1,
        kind="developer",
        state="done",
        difficulty=4,
        files=["a.py"],
    )
    metrics.add_rating_change(
        conn,
        LOCAL,
        "coding",
        5.0,
        4.75,
        at="2026-09-30T12:00:00+02:00",
        ticket_id=ticket,
        result="finding F1",
    )
    data = by_kind_data(conn, "coucou")
    rows = data["rows"]
    assert len(rows) == 0
    conn.close()


def test_by_kind_gap_words_better_when_above_plus_5(serve, db_path):
    """Gap above +5 reads 'better'."""
    from factory_dashboard.agents import by_kind_data
    from runner import metrics

    conn = metrics.open_db(db_path)
    project = metrics.upsert_project(conn, "coucou")
    f1 = metrics.upsert_milestone(conn, project, "f1")
    # Need 3+ tickets to avoid "too few to say"
    for i in range(3):
        ticket = metrics.upsert_ticket(
            conn,
            project,
            f"f1-94-good-{i}",
            milestone_id=f1,
            kind="developer",
            state="done",
            difficulty=3,
            files=["a.html"],
        )
        metrics.add_rating_change(
            conn,
            LOCAL,
            "coding",
            3.0,
            3.5,
            at=f"2026-09-30T{12 + i}:00:00+02:00",
            ticket_id=ticket,
            result="merged at the first attempt",
        )
    data = by_kind_data(conn, "coucou")
    rows = data["rows"]
    assert len(rows) == 1
    # Score=100, expected≈50, gap≈50 → "better"
    assert rows[0]["gap_words"] == "better"
    conn.close()


def test_by_kind_gap_words_worse_when_below_minus_5(serve, db_path):
    """Gap below −5 reads 'worse'."""
    from factory_dashboard.agents import by_kind_data
    from runner import metrics

    conn = metrics.open_db(db_path)
    project = metrics.upsert_project(conn, "coucou")
    f1 = metrics.upsert_milestone(conn, project, "f1")
    # Need 3+ tickets to avoid "too few to say"
    for i in range(3):
        ticket = metrics.upsert_ticket(
            conn,
            project,
            f"f1-93-bad-{i}",
            milestone_id=f1,
            kind="developer",
            state="done",
            difficulty=7,
            files=["a.py"],
        )
        # Rating 7, difficulty 7 → expected ≈ 0.5, result 0 → gap ≈ −0.5 = −50 points
        metrics.add_rating_change(
            conn,
            LOCAL,
            "coding",
            7.0,
            6.5,
            at=f"2026-09-30T{12 + i}:00:00+02:00",
            ticket_id=ticket,
            result="not merged",
        )
    data = by_kind_data(conn, "coucou")
    rows = data["rows"]
    assert len(rows) == 1
    assert rows[0]["gap_words"] == "worse"
    conn.close()


def test_by_kind_gap_words_as_rated_when_within_5(serve, db_path):
    """Gap within ±5 reads 'as rated'."""
    from factory_dashboard.agents import by_kind_data
    from runner import metrics

    conn = metrics.open_db(db_path)
    project = metrics.upsert_project(conn, "coucou")
    f1 = metrics.upsert_milestone(conn, project, "f1")
    # Need 3+ tickets to avoid "too few to say"
    for i in range(3):
        ticket = metrics.upsert_ticket(
            conn,
            project,
            f"f1-92-rated-{i}",
            milestone_id=f1,
            kind="developer",
            state="done",
            difficulty=5,
            files=["a.py"],
        )
        # Rating 5, difficulty 5 → expected ≈ 0.5, result 0.5 → gap ≈ 0
        metrics.add_rating_change(
            conn,
            LOCAL,
            "coding",
            5.0,
            5.5,
            at=f"2026-09-30T{12 + i}:00:00+02:00",
            ticket_id=ticket,
            result="merged later",
        )
    data = by_kind_data(conn, "coucou")
    rows = data["rows"]
    assert len(rows) == 1
    assert rows[0]["gap_words"] == "as rated"
    conn.close()


def test_by_kind_gap_words_too_few_when_under_3_tickets(serve, db_path):
    """Fewer than 3 tickets says 'too few to say'."""
    from factory_dashboard.agents import by_kind_data
    from runner import metrics

    conn = metrics.open_db(db_path)
    project = metrics.upsert_project(conn, "coucou")
    f1 = metrics.upsert_milestone(conn, project, "f1")
    ticket = metrics.upsert_ticket(
        conn,
        project,
        "f1-91-few",
        milestone_id=f1,
        kind="developer",
        state="done",
        difficulty=3,
        files=["a.html"],
    )
    metrics.add_rating_change(
        conn,
        LOCAL,
        "coding",
        3.0,
        3.5,
        at="2026-09-30T12:00:00+02:00",
        ticket_id=ticket,
        result="merged at the first attempt",
    )
    data = by_kind_data(conn, "coucou")
    rows = data["rows"]
    assert len(rows) == 1
    assert rows[0]["few"] is True
    assert rows[0]["gap_words"] == "too few to say"
    conn.close()


def test_by_kind_milestone_filter_limits_bay(serve, db_path):
    """The milestone filter limits the bay like it limits Ratings."""
    from factory_dashboard.agents import by_kind_data
    from runner import metrics

    conn = metrics.open_db(db_path)
    project = metrics.upsert_project(conn, "coucou")
    f1 = metrics.upsert_milestone(conn, project, "f1")
    m4 = metrics.upsert_milestone(conn, project, "m4")
    # Ticket in f1
    ticket_f1 = metrics.upsert_ticket(
        conn,
        project,
        "f1-90-f1",
        milestone_id=f1,
        kind="developer",
        state="done",
        difficulty=4,
        files=["a.html"],
    )
    metrics.add_rating_change(
        conn,
        LOCAL,
        "coding",
        4.0,
        4.5,
        at="2026-09-30T12:00:00+02:00",
        ticket_id=ticket_f1,
        result="merged at the first attempt",
    )
    # Ticket in m4
    ticket_m4 = metrics.upsert_ticket(
        conn,
        project,
        "m4-99-m4",
        milestone_id=m4,
        kind="developer",
        state="done",
        difficulty=2,
        files=["b.py"],
    )
    metrics.add_rating_change(
        conn,
        LOCAL,
        "coding",
        4.0,
        4.5,
        at="2026-09-20T12:00:00+02:00",
        ticket_id=ticket_m4,
        result="merged at the first attempt",
    )
    # With milestone=f1, only the f1 ticket should appear
    data_f1 = by_kind_data(conn, "coucou", milestone="f1")
    f1_rows = [r for r in data_f1["rows"] if r["agent"] == LOCAL]
    assert len(f1_rows) == 1
    assert f1_rows[0]["tickets"] == 1
    # With no milestone, both should appear
    data_all = by_kind_data(conn, "coucou")
    all_rows = [r for r in data_all["rows"] if r["agent"] == LOCAL]
    assert len(all_rows) == 2
    conn.close()


def test_by_kind_no_coding_games_says_so(serve):
    """With no coding games the bay says so."""
    html = serve(live=False).get("/agents").text
    assert "No coding games to show" in html


def test_by_kind_separates_pages_and_code(serve, db_path):
    """Pages and Code, no pages are separate rows for the same agent."""
    from factory_dashboard.agents import by_kind_data
    from runner import metrics

    conn = metrics.open_db(db_path)
    project = metrics.upsert_project(conn, "coucou")
    f1 = metrics.upsert_milestone(conn, project, "f1")
    # Pages ticket
    ticket_pages = metrics.upsert_ticket(
        conn,
        project,
        "f1-89-pages",
        milestone_id=f1,
        kind="developer",
        state="done",
        difficulty=4,
        files=["a.html"],
    )
    metrics.add_rating_change(
        conn,
        LOCAL,
        "coding",
        4.0,
        4.5,
        at="2026-09-30T12:00:00+02:00",
        ticket_id=ticket_pages,
        result="merged at the first attempt",
    )
    # Code ticket
    ticket_code = metrics.upsert_ticket(
        conn,
        project,
        "f1-88-code",
        milestone_id=f1,
        kind="developer",
        state="done",
        difficulty=4,
        files=["b.py"],
    )
    metrics.add_rating_change(
        conn,
        LOCAL,
        "coding",
        4.0,
        4.5,
        at="2026-09-30T13:00:00+02:00",
        ticket_id=ticket_code,
        result="merged at the first attempt",
    )
    data = by_kind_data(conn, "coucou")
    rows = [r for r in data["rows"] if r["agent"] == LOCAL]
    kinds = {r["kind"] for r in rows}
    assert "Pages" in kinds
    assert "Code, no pages" in kinds
    conn.close()


def test_by_kind_expected_uses_difficulty_corrected_when_set(serve, db_path):
    """Expected uses difficulty_corrected when set, else difficulty."""
    from factory_dashboard.agents import by_kind_data
    from runner import metrics
    from runner.ratings import expected as rating_expected

    conn = metrics.open_db(db_path)
    project = metrics.upsert_project(conn, "coucou")
    f1 = metrics.upsert_milestone(conn, project, "f1")
    # Ticket with difficulty_corrected
    ticket_corrected = metrics.upsert_ticket(
        conn,
        project,
        "f1-87-corrected",
        milestone_id=f1,
        kind="developer",
        state="done",
        difficulty=5,
        difficulty_corrected=3,
        files=["a.py"],
    )
    metrics.add_rating_change(
        conn,
        LOCAL,
        "coding",
        4.0,
        4.5,
        at="2026-09-30T12:00:00+02:00",
        ticket_id=ticket_corrected,
        result="merged at the first attempt",
    )
    # Ticket without difficulty_corrected
    ticket_no_corrected = metrics.upsert_ticket(
        conn,
        project,
        "f1-86-no-corrected",
        milestone_id=f1,
        kind="developer",
        state="done",
        difficulty=6,
        files=["b.py"],
    )
    metrics.add_rating_change(
        conn,
        LOCAL,
        "coding",
        4.0,
        4.5,
        at="2026-09-30T13:00:00+02:00",
        ticket_id=ticket_no_corrected,
        result="merged at the first attempt",
    )
    data = by_kind_data(conn, "coucou")
    rows = [r for r in data["rows"] if r["agent"] == LOCAL]
    assert len(rows) == 1
    # Both tickets are Code, no pages, so their expected is averaged
    # difficulty_corrected=3 for first, difficulty=6 for second
    exp1 = rating_expected(4.0, 3)
    exp2 = rating_expected(4.0, 6)
    expected_avg = round((exp1 + exp2) / 2 * 100)
    assert data["rows"][0]["expected"] == expected_avg
    conn.close()


def _seed_page_games(db_path, games, files=("factory_dashboard/templates/x.html",)):
    """Coding games of LOCAL on page tickets: ``(result, before, difficulty)`` each."""
    from runner import metrics

    conn = metrics.open_db(db_path)
    project = metrics.upsert_project(conn, "coucou")
    f1 = metrics.upsert_milestone(conn, project, "f1")
    for i, (result, before, difficulty) in enumerate(games):
        ticket = metrics.upsert_ticket(
            conn,
            project,
            f"f80-9{i}-page",
            milestone_id=f1,
            kind="developer",
            state="done",
            difficulty=difficulty,
            files=list(files),
        )
        metrics.add_rating_change(
            conn,
            LOCAL,
            "coding",
            before,
            before,
            at=f"2026-09-30T1{i}:00:00+02:00",
            ticket_id=ticket,
            result=result,
        )
    return conn


def test_by_kind_pages_row_averages_three_games(db_path):
    """Merged first (1), merged later (0.5) and not merged (0): 3 tickets, 50%, and expected the
    average of each game's own ``expected(before, difficulty)``."""
    from factory_dashboard.agents import by_kind_data
    from runner.ratings import expected

    games = [
        ("merged at the first attempt", 4.0, 3),
        ("merged later", 5.0, 6),
        ("not merged", 3.0, 4),
    ]
    conn = _seed_page_games(db_path, games)
    (row,) = by_kind_data(conn, "coucou")["rows"]
    conn.close()
    assert (row["kind"], row["tickets"], row["score"]) == ("Pages", 3, 50)
    assert row["expected"] == round(100 * sum(expected(b, d) for _, b, d in games) / 3)
    assert row["few"] is False


def test_by_kind_skips_a_game_whose_ticket_has_no_difficulty(db_path):
    from factory_dashboard.agents import by_kind_data

    conn = _seed_page_games(
        db_path, [("merged at the first attempt", 4.0, 3), ("not merged", 4.0, None)]
    )
    (row,) = by_kind_data(conn, "coucou")["rows"]
    conn.close()
    assert (row["tickets"], row["score"]) == (1, 100)


def test_by_kind_bay_shows_each_row_on_the_page(serve, db_path):
    """The page draws the row's agent, kind, count, score and words, not the empty line."""
    conn = _seed_page_games(db_path, [("merged at the first attempt", 3.0, 3)] * 3)
    conn.close()
    html = serve(live=False).get("/agents").text
    bay = section(html, "by-kind")
    assert f"{LOCAL} Pages 3 100% 50% +50 better" in bay
    assert "No coding games to show" not in bay
    assert "var(--qwen)" in section_raw(html, "by-kind")


def test_by_kind_as_rated_gap_carries_its_sign(serve, db_path):
    """A gap within 5 points is signed like "+50 better": score 50, expected 46, "+4 as rated"."""
    conn = _seed_page_games(db_path, [("merged later", 2.7, 3)] * 3)
    conn.close()
    bay = section(serve(live=False).get("/agents").text, "by-kind")
    assert f"{LOCAL} Pages 3 50% 46% +4 as rated" in bay


def write_lead_tickets(conn: sqlite3.Connection) -> None:
    """On top of ``write_fixture``: one Sonnet lead ticket (d4) and one Opus lead ticket (d5).

    The Sonnet ticket (difficulty 4) is a non-Opus lead ticket; the Opus ticket (difficulty 5)
    is an Opus lead ticket. Both are merged with a passed job.
    """
    project = metrics.upsert_project(conn, PROJECT)
    f1 = metrics.upsert_milestone(conn, project, "f1")
    run = metrics.upsert_run(conn, project, "20261001-100000", command="milestone f1")

    # Sonnet lead ticket (difficulty 4, non-Opus)
    sonnet_ticket = metrics.upsert_ticket(
        conn,
        project,
        "f1-99-sonnet",
        milestone_id=f1,
        kind="lead",
        state="done",
        difficulty=4,
        merged_by=SONNET,
        commit="s" * 40,
    )
    metrics.start_job(
        conn,
        run,
        ticket_id=sonnet_ticket,
        milestone_id=f1,
        role="lead-ticket",
        agent=SONNET,
        attempt=1,
        started="2026-10-01T10:00:00+02:00",
    )
    metrics.finish_job(
        conn,
        metrics.start_job(
            conn,
            run,
            ticket_id=sonnet_ticket,
            milestone_id=f1,
            role="lead-ticket",
            agent=SONNET,
            attempt=1,
            started="2026-10-01T10:00:00+02:00",
        ),
        ended="2026-10-01T10:10:00+02:00",
        outcome="passed",
        cost_usd=0.50,
        tokens_in=10_000,
        tokens_cached=100_000,
        tokens_out=2_000,
    )

    # Opus lead ticket (difficulty 5, Opus)
    opus_ticket = metrics.upsert_ticket(
        conn,
        project,
        "f1-98-opus",
        milestone_id=f1,
        kind="lead",
        state="done",
        difficulty=5,
        merged_by=OPUS,
        commit="o" * 40,
    )
    metrics.start_job(
        conn,
        run,
        ticket_id=opus_ticket,
        milestone_id=f1,
        role="lead-ticket",
        agent=OPUS,
        attempt=1,
        started="2026-10-01T11:00:00+02:00",
    )
    metrics.finish_job(
        conn,
        metrics.start_job(
            conn,
            run,
            ticket_id=opus_ticket,
            milestone_id=f1,
            role="lead-ticket",
            agent=OPUS,
            attempt=1,
            started="2026-10-01T11:00:00+02:00",
        ),
        ended="2026-10-01T11:10:00+02:00",
        outcome="passed",
        cost_usd=2.00,
        tokens_in=10_000,
        tokens_cached=100_000,
        tokens_out=2_000,
    )

    # Unlisted role "triage" for testing that unknown roles get a column after the known ones
    metrics.start_job(
        conn,
        run,
        ticket_id=None,
        milestone_id=f1,
        role="triage",
        agent=LOCAL,
        attempt=1,
        started="2026-10-01T12:00:00+02:00",
    )
    metrics.finish_job(
        conn,
        metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=f1,
            role="triage",
            agent=LOCAL,
            attempt=1,
            started="2026-10-01T12:00:00+02:00",
        ),
        ended="2026-10-01T12:05:00+02:00",
        outcome="passed",
    )


@pytest.fixture
def lead_client(db_path: Path) -> TestClient:
    """A client over the fixture plus non-Opus lead tickets (Sonnet d4 + Opus d5)."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = metrics.open_db(db_path)
    try:
        write_lead_tickets(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_lead_panel_shows_with_non_opus_lead_ticket(lead_client):
    """With Sonnet and Opus lead tickets, the panel shows the saving, two bars and a table row."""
    html = lead_client.get("/agents").text
    # Panel section exists
    assert 'id="lead"' in html
    panel = section(html, "lead")
    # Readout shows who saved how much, and the sentence beside it
    assert "$2.50 saved by Sonnet" in panel
    assert "Sonnet's 1 easy lead ticket cost $0.50 ." in panel
    assert "would have spent about $3.00 : 83% less." in panel
    # Two bars, each its label then its dollars
    assert "Opus would have $3.00 Sonnet spent $0.50" in panel
    # Table rows per agent-band
    table_raw = section_raw(html, "lead")
    assert "claude-sonnet" in table_raw
    assert "claude-opus" in table_raw
    # Difficulty band for Sonnet (d4 → "difficulty 4 or below")
    assert "difficulty 4 or below" in panel
    # Opus d5 → "difficulty 5 and up"
    assert "difficulty 5 and up" in panel
    assert lead_headers(html) == [
        "Model",
        "Tickets",
        "Merged",
        "First time",
        "Step-ups",
        "$ each",
        "Reviewed",
        "Should-fix per 10",
        "Blocking",
    ]
    sonnet_row = lead_row(html, "claude-sonnet")
    assert sonnet_row["Tickets"] == "difficulty 4 or below"
    assert sonnet_row["Merged"] == "1 of 1"
    assert sonnet_row["First time"] == "1"
    assert sonnet_row["Step-ups"] == "0"
    assert sonnet_row["$ each"] == "$0.50"
    assert sonnet_row["Reviewed"] == "1"
    assert sonnet_row["Should-fix per 10"] == "0.0"
    assert sonnet_row["Blocking"] == "0"
    assert lead_row(html, "claude-opus")["Step-ups"] == "–"
    assert (
        "First time: merged by its first attempt, a job parked by Claude's limit or "
        "interrupted not counted. Step-ups: Opus's attempt after Sonnet's failed. "
        "Should-fix per 10: the milestone reviews' should-fix findings on that model's "
        "tickets, per 10 tickets reviewed so far."
    ) in panel
    # Bar widths: Sonnet fill approximately 17% of Opus would-have
    assert re.search(r"width:17%", section_raw(html, "lead"))


def lead_headers(html: str) -> list[str]:
    return re.findall(r"<th[^>]*>([^<]+)</th>", section_raw(html, "lead"))


def lead_row(html: str, agent: str) -> dict[str, str]:
    """The lead table's first row for ``agent``, by column heading."""
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", section_raw(html, "lead"), re.S):
        cells = [c.strip() for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if cells and cells[0] == agent:
            return dict(zip(lead_headers(html), cells, strict=True))
    raise AssertionError(f"no {agent} row in the lead table")


def test_lead_should_fix_per_10_counts_findings_on_reviewed_tickets(lead_client, db_path):
    conn = metrics.open_db(db_path)
    try:
        ticket = conn.execute(
            "SELECT id, milestone_id FROM tickets WHERE ticket = 'f1-99-sonnet'"
        ).fetchone()
        metrics.add_finding(
            conn, ticket["milestone_id"], "f1-S1", ticket_id=ticket["id"], severity="should-fix"
        )
    finally:
        conn.close()
    html = lead_client.get("/agents").text
    assert lead_row(html, "claude-sonnet")["Should-fix per 10"] == "10.0"


def test_lead_says_more_when_sonnet_cost_more_than_opus_would_have(lead_client, db_path):
    conn = metrics.open_db(db_path)
    try:
        conn.execute("UPDATE jobs SET cost_usd = 6.0 WHERE agent = ? AND cost_usd = 0.5", (SONNET,))
        conn.commit()
    finally:
        conn.close()
    html = lead_client.get("/agents").text
    assert "would have spent about $3.00 : 100% more." in section(html, "lead")
    # Both bars keep one scale: the longer one fills its track
    raw = section_raw(html, "lead")
    assert re.findall(r'class="fill" style="width:(\d+)%', raw) == ["50", "100"]


def test_lead_panel_390px_table_scrolls_without_page_overflow(page, lead_client):
    """The 390 px panel table scrolls; nothing overflows the page."""
    page.set_viewport_size({"width": 390, "height": 800})
    open_page(page, lead_client, "/agents", origin=LAN)
    table = page.locator("#lead table")
    table.wait_for(state="visible", timeout=5000)
    # Table is wider than the viewport (scrolling is needed)
    table_w = table.bounding_box()["width"]
    assert table_w > 390, f"table width {table_w} not wider than 390 px"
    # It scrolls inside its own box, and the page itself has nothing to scroll sideways
    assert table.evaluate("el => el.parentElement.scrollWidth > el.parentElement.clientWidth")
    assert table.evaluate("el => getComputedStyle(el.parentElement).overflowX") == "auto"
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    # The readout's sentence sits under the amount, and both bars show with their dollars
    amount = page.locator("#lead .big").bounding_box()
    sentence = page.locator("#lead .readout p").bounding_box()
    assert sentence["y"] >= amount["y"] + amount["height"]
    for bar in ("opus", "sonnet"):
        for part in ("fill", "val"):
            box = page.locator(f"#lead .bar.{bar} .{part}").bounding_box()
            assert box["width"] > 0 and box["x"] + box["width"] <= 390


def test_lead_panel_absent_without_non_opus_lead_ticket(serve):
    """With no non-Opus lead ticket there is no panel."""
    html = serve(live=False).get("/agents").text
    assert 'id="lead"' not in html


def test_lead_panel_sonnet_totals_exclude_opus_rows(lead_client):
    """f179-07: Sonnet totals must not include Opus-owned tickets."""
    html = lead_client.get("/agents").text
    lead_raw = section_raw(html, "lead")
    # The panel section must have the 'lead' class for CSS to apply
    assert re.search(r'<section[^>]*\bid="lead"[^>]*class="[^"]*lead[^"]*"', html)
    # Sonnet bar width reflects only non-Opus dollars vs non-Opus would-have
    # Sonnet row: would_have=$3.00 (Opus mean at d4), dollars=$0.50 → 17%
    assert re.search(r"width:17%", lead_raw)
    # Total saved is only from non-Opus rows: $2.50
    assert "$2.50" in section(html, "lead")


def test_who_did_what_has_lead_ticket_and_planner_columns(client):
    """D5: "Who did what" has lead-ticket and planner columns, in D5's order."""
    html = client.get("/agents").text
    # Extract column headers from raw HTML
    roles_raw = section_raw(html, "roles")
    headers = re.findall(r"<th[^>]*>([^<]+)</th>", roles_raw)
    # D5 order: developer, last-attempt, lead-ticket, direction, escalation,
    # checkpoint, review, planner
    expected_order = [
        "developer",
        "last-attempt",
        "lead-ticket",
        "direction",
        "escalation",
        "checkpoint",
        "review",
        "planner",
    ]
    # The roles somebody has done, in D5's order: no column for the others.
    done = headers[1:]
    assert {"developer", "lead-ticket", "review"} <= set(done)
    assert "planner" not in done
    assert done == [r for r in expected_order if r in done]


def test_unlisted_role_column_appears_after_known_roles(lead_client):
    """A role not in the known list gets a column after the known ones."""
    html = lead_client.get("/agents").text
    roles_raw = section_raw(html, "roles")
    headers = re.findall(r"<th[^>]*>([^<]+)</th>", roles_raw)
    # The lead_client fixture has a "triage" role job
    assert "triage" in headers, f"unlisted role 'triage' missing; got {headers}"
    # Verify it appears after the last known role anybody has done (review)
    last_known = "review"
    last_idx = headers.index(last_known)
    triage_idx = headers.index("triage")
    assert triage_idx > last_idx, f"'triage' ({triage_idx}) not after '{last_known}' ({last_idx})"


def test_lead_bars_scale_to_their_inline_width(page, lead_client):
    """The Sonnet and Opus fills show at their inline widths, the ratio is about 0.17."""
    page.set_viewport_size(DISPLAY)
    open_page(page, lead_client, "/agents", origin=LAN)
    sonnet_fill = page.locator(".bar.sonnet .fill")
    opus_fill = page.locator(".bar.opus .fill")
    sonnet_fill.wait_for(state="visible", timeout=5000)
    opus_fill.wait_for(state="visible", timeout=5000)
    sonnet_w = sonnet_fill.bounding_box()["width"]
    opus_w = opus_fill.bounding_box()["width"]
    assert sonnet_w > 0 and opus_w > 0
    ratio = sonnet_w / opus_w
    assert 0.15 <= ratio <= 0.19, f"ratio {ratio:.3f} not about 0.17"
    assert sonnet_fill.is_visible()
    assert opus_fill.is_visible()
    sonnet_label = page.locator(".bar.sonnet .label")
    opus_label = page.locator(".bar.opus .label")
    sonnet_label.wait_for(state="visible", timeout=5000)
    opus_label.wait_for(state="visible", timeout=5000)
    assert sonnet_label.is_visible()
    assert opus_label.is_visible()
    # Each bar is one line from the same left edge: label, fill, dollars
    assert sonnet_fill.bounding_box()["x"] == pytest.approx(opus_fill.bounding_box()["x"], abs=1)
    for bar in ("opus", "sonnet"):
        label, fill, val = (
            page.locator(f".bar.{bar} .{part}").bounding_box() for part in ("label", "fill", "val")
        )
        assert label["x"] + label["width"] <= fill["x"]
        assert fill["x"] + fill["width"] <= val["x"]
        assert abs((label["y"] + label["height"] / 2) - (val["y"] + val["height"] / 2)) < 4


def plates(html: str) -> dict[str, tuple[str, list[tuple[str, str]]]]:
    """The machine plates in order: by agent, its work and its (value, words) readouts."""
    found = {}
    for body in re.findall(r'<article class="machine"[^>]*>(.*?)</article>', html, re.S):
        name, work = re.findall(r"<(?:h2|p)>(.*?)</(?:h2|p)>", body, re.S)
        found[name] = (
            work.replace("&#39;", "'"),
            re.findall(r"<b>(.*?)</b><span>(.*?)</span>", body),
        )
    return found


def test_a_plate_per_agent_at_work_the_dearest_first(serve):
    html = serve(live=False).get("/agents").text
    found = plates(html)
    assert list(found) == [OPUS, SONNET, LOCAL]
    work, readouts = found[OPUS]
    # most first, ties in the roles' own order, three at most (not the escalation)
    assert work == "reviews, lead tickets, directions"
    assert [words for _, words in readouts] == ["Merged", "Reviews", "Spent"]
    assert readouts[:2] == [("2", "Merged"), ("2", "Reviews")]
    assert found[SONNET] == ("checkpoints", [("1", "Checkpoints"), ("$0.30", "Spent")])
    assert found[LOCAL] == (
        "developer tickets, last tries",
        [("2", "Merged"), ("67%", "First time"), ("25.0", "Minutes a merge"), ("$0", "Spent")],
    )
    assert html.index('class="page-plate"') < html.index('class="machine"')
    assert html.index('class="machine"') < html.index("<table")


BUSY = "ollama-nemotron-3-ultra-550b-instruct-preview-long"


def write_plate_agents(conn: sqlite3.Connection) -> None:
    """On top of the fixture: an agent with probes only; one with every readout, whose merged
    ticket failed first (0% first time); and one with no job in 30 days."""
    project = metrics.upsert_project(conn, PROJECT)
    f1 = metrics.upsert_milestone(conn, project, "f1")
    run = metrics.upsert_run(conn, project, "20261001-080000")
    _job(conn, run, f1, None, "probe", "claude-haiku", 1, "passed", cost_usd=0.01)
    ticket = metrics.upsert_ticket(
        conn, project, "f1-70-x", milestone_id=f1, kind="developer", merged_by=BUSY
    )
    _job(conn, run, f1, ticket, "developer", BUSY, 1, "failed")
    _job(conn, run, f1, ticket, "developer", BUSY, 2, "passed")
    roles = ("review", "planner", "planner", "checkpoint", "probe", "probe", "probe")
    for attempt, role in enumerate(roles, start=2):  # 1 is the other agent's probe
        _job(conn, run, f1, None, role, BUSY, attempt, "passed")
    old = metrics.start_job(
        conn,
        run,
        ticket_id=None,
        milestone_id=f1,
        role="planner",
        agent="ollama-old",
        attempt=1,
        started="2026-08-01T10:00:00+02:00",
    )
    metrics.finish_job(conn, old, ended="2026-08-01T10:10:00+02:00", outcome="passed")


@pytest.fixture
def plates_client(db_path: Path) -> TestClient:
    """A client over the fixture, ``write_models``'s rows and ``write_plate_agents``'s."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = metrics.open_db(db_path)
    try:
        write_models(conn)
        write_plate_agents(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_a_plate_says_what_it_has_and_no_zero(plates_client):
    found = plates(plates_client.get("/agents").text)
    assert "ollama-old" not in found
    assert found["claude-haiku"] == ("only answers the runner's checks", [("$0.01", "Spent")])
    work, readouts = found[BUSY]
    # the runner's checks are no kind of work beside real ones, however many
    assert work == "developer tickets, replies to you, checkpoints"
    # 0% first time is left out, so the next ones move up; the fourth place is Spent's
    assert [words for _, words in readouts] == ["Merged", "Reviews", "Replies to you", "Spent"]
    for _, numbers in found.values():
        for value, words in numbers:
            assert words == "Spent" or value not in ("–", "0", "0%", "0.0", "None")


def test_plates_and_folds_at_390px(page, plates_client):
    page.set_viewport_size({"width": 390, "height": 800})
    open_page(page, plates_client, "/agents", origin=LAN)
    machines = page.locator(".machine").all()
    assert len(machines) == 5
    boxes = [machine.bounding_box() for machine in machines]
    for above, below in pairwise(boxes):
        assert below["y"] >= above["y"] + above["height"]
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    for machine, box in zip(machines, boxes, strict=True):
        name = machine.locator("h2")
        assert name.evaluate("el => el.scrollWidth <= el.clientWidth")
        drawn = name.bounding_box()
        assert drawn["x"] >= box["x"] and drawn["x"] + drawn["width"] <= box["x"] + box["width"]
    for fold in (".fold.by-model", ".fold.unused"):
        summary = page.locator(f"{fold} > summary")
        assert summary.bounding_box()["height"] >= 44
        ground = summary.evaluate("el => getComputedStyle(el).backgroundColor")
        assert ground == token_colour(page, "--plate")
        summary.click()
        assert page.locator(f"{fold} table").is_visible()
