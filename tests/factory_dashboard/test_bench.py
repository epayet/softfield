import json
import re
import sqlite3
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from factory_dashboard import bench
from runner import metrics
from tests.factory_dashboard.conftest import LOCAL, NOW, OTHER_LOCAL, PROJECT, open_page


def text(html: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def sides(html: str) -> dict[str, list[str]]:
    """Each compared ticket's two sides, as text."""
    found = {}
    for tr in re.findall(r"<tr>\s*<td class=\"what\">.*?</tr>", html, re.S):
        what, _, benched, rival = re.findall(r"<td.*?</td>", tr, re.S)
        found[text(what).split()[0]] = [text(benched), text(rival)]
    return found


def scores(html: str) -> list[str]:
    return [text(s) for s in re.findall(r'<article class="score".*?</article>', html, re.S)]


def replay(
    conn: sqlite3.Connection,
    ticket: str,
    agent: str,
    *tries: tuple[str, str | None],
    run: str = "bench-20261001-100000",
) -> list[int]:
    """One bench replay: a job per (outcome, note), 10 minutes each."""
    project = metrics.upsert_project(conn, PROJECT)
    row = conn.execute("SELECT id, milestone_id FROM tickets WHERE ticket = ?", (ticket,))
    ticket_id, milestone_id = row.fetchone()
    run_id = metrics.upsert_run(conn, project, run, command="bench")
    done = conn.execute(
        "SELECT count(*) FROM jobs WHERE role = 'bench' AND ticket_id = ?", (ticket_id,)
    ).fetchone()[0]
    ids = []
    for n, (outcome, note) in enumerate(tries, 1):
        job = metrics.start_job(
            conn,
            run_id,
            ticket_id=ticket_id,
            milestone_id=milestone_id,
            role="bench",
            agent=agent,
            attempt=done + n,
            started="2026-10-01T10:00:00+02:00",
            log_path=f".softfield/var/bench/{run}/{ticket}-{agent}/opencode-{n}.jsonl",
        )
        if outcome != "running":
            metrics.finish_job(
                conn, job, ended="2026-10-01T10:10:00+02:00", outcome=outcome, note=note
            )
        ids.append(job)
    return ids


@pytest.fixture
def conn(db_path: Path) -> Iterator[sqlite3.Connection]:
    conn = metrics.open_db(db_path)
    yield conn
    conn.close()


@pytest.fixture
def shown(db_path: Path, conn: sqlite3.Connection) -> Callable[[str], str]:
    """A page's HTML, once the test's rows are saved."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    def get(path: str = "/bench") -> str:
        conn.commit()
        app = create_app(db_path, PROJECT)
        app.dependency_overrides[get_now] = lambda: NOW
        html: str = TestClient(app, base_url="http://127.0.0.1:8765").get(path).text
        return html

    return get


@pytest.fixture
def bench_client(db_path: Path, conn: sqlite3.Connection) -> TestClient:
    """A client with one replay of ``f1-02-escalated``."""
    from factory_dashboard.app import create_app

    replay(conn, "f1-02-escalated", OTHER_LOCAL, ("failed", None), ("passed", None))
    conn.commit()
    return TestClient(create_app(db_path, PROJECT), base_url="http://127.0.0.1:8765")


FAILED, PASSED = ("failed", None), ("passed", None)


def test_a_benched_agent_is_scored_against_the_real_work_on_the_same_tickets(conn, shown):
    """LOCAL passed f1-01 first time for real and failed all its tries at f1-02."""
    replay(conn, "f1-01-first", OTHER_LOCAL, FAILED, FAILED, PASSED)  # the third is Claude's
    replay(conn, "f1-02-escalated", OTHER_LOCAL, FAILED, PASSED)
    html = shown()
    benched, real = scores(html)
    assert benched.startswith(
        f"{OTHER_LOCAL} 1 of 2 done without Claude 0 of 2 right first time 0.7 h"
    )
    assert real.startswith(f"{LOCAL} 1 of 2 done without Claude 1 of 2 right first time")
    assert "2 of 2 tickets compared" in text(html)
    assert sides(html)["f1-01-first"][1].endswith(f"{LOCAL}, its real work")


def test_a_ticket_still_being_replayed_is_shown_and_not_scored(conn, shown):
    replay(conn, "f1-01-first", OTHER_LOCAL, FAILED, ("running", None))
    html = shown()
    assert scores(html) == []
    assert "0 of 1 ticket compared" in text(html)
    assert "running" in sides(html)["f1-01-first"][0]


@pytest.mark.parametrize("stop", ["interrupted", "refused"])
def test_a_replay_stopped_short_is_not_scored(conn, shown, stop):
    replay(conn, "f1-01-first", OTHER_LOCAL, FAILED, (stop, None))
    assert scores(shown()) == []


def test_the_rivals_own_replay_takes_the_place_of_its_real_work(conn, shown):
    replay(conn, "f1-02-escalated", OTHER_LOCAL, FAILED, PASSED)
    replay(conn, "f1-02-escalated", LOCAL, PASSED)
    html = shown()
    section = html[html.index(f'aria-label="{OTHER_LOCAL}"') :].split("</section>")[0]
    assert sides(section)["f1-02-escalated"][1] == f"passed 10 min {LOCAL}, replayed"


def test_only_the_latest_replay_of_a_ticket_counts(conn, shown):
    replay(conn, "f1-01-first", OTHER_LOCAL, PASSED)
    replay(conn, "f1-01-first", OTHER_LOCAL, FAILED, FAILED, run="bench-20261002-100000")
    assert scores(shown())[0].startswith(f"{OTHER_LOCAL} 0 of 1 done without Claude")


def test_a_void_replay_counts_for_nobody_and_is_folded_away(conn, shown):
    replay(conn, "f1-01-first", OTHER_LOCAL, ("void", "changed the main checkout"))
    html = shown()
    assert sides(html) == {} and scores(html) == []
    fold = re.search(r'<details class="fold void">.*?</details>', html, re.S)
    assert fold and "1 replay that counts for nobody" in text(fold[0])
    assert f"f1-01-first · {OTHER_LOCAL}" in text(fold[0])


def test_a_try_says_what_stopped_it(conn, shown):
    first, second = replay(
        conn,
        "f1-01-first",
        OTHER_LOCAL,
        ("failed", "stopped: no edit after 20 min; would escalate"),
        ("failed", "would escalate"),
    )
    gates = [{"name": "lint", "ok": True}, {"name": "task-tests", "ok": False}]
    conn.execute("UPDATE jobs SET gates = ? WHERE id = ?", (json.dumps(gates), second))
    html = shown()
    assert sides(html)["f1-01-first"][0] == ("no edit after 20 min 10 min failed task-tests 10 min")
    assert f'href="/jobs/{first}?project=coucou"' in html


def test_on_a_phone_both_sides_of_a_ticket_are_in_view(page, bench_client):
    page.set_viewport_size({"width": 390, "height": 800})
    open_page(page, bench_client, "/bench")
    sides = page.locator(".match .side")
    assert sides.count() == 2
    for box in (sides.nth(n).bounding_box() for n in range(2)):
        assert box["x"] >= 0 and box["x"] + box["width"] <= 390
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


def test_what_a_try_wrote_opens_from_its_row(conn, shown, tmp_path):
    first, second = replay(conn, "f1-01-first", OTHER_LOCAL, FAILED, PASSED)
    repo = tmp_path / "coucou-repo"
    logs = repo / f".softfield/var/bench/bench-20261001-100000/f1-01-first-{OTHER_LOCAL}"
    logs.mkdir(parents=True)
    (logs / "work-2.diff").write_text("diff --git a/x.html b/x.html\n-<b>old</b>\n+<b>new</b>\n")
    conn.execute("UPDATE projects SET repo = ? WHERE name = ?", (str(repo), PROJECT))
    html = shown()
    assert f'href="/bench/{second}/work?project=coucou"' in html
    assert f"/bench/{first}/work" not in html  # nothing was kept for it
    work = shown(f"/bench/{second}/work")
    assert '<span class="add">+&lt;b&gt;new&lt;/b&gt;' in work
    assert '<span class="del">-&lt;b&gt;old&lt;/b&gt;' in work
    assert shown(f"/bench/{first}/work") == "Not found"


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
