"""The History page (F298 D1, D2, f298-02): the chosen stretch card by card, newest first."""

import re
import sqlite3
from datetime import UTC, datetime
from html import unescape
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from factory_dashboard.app import create_app, get_now
from runner import metrics
from tests.factory_dashboard.conftest import OTHER, PROJECT, open_page

NOW = datetime(2026, 10, 2, 12, 0, tzinfo=UTC)
TODAY = "2026-10-02T00:00:00+00:00"
QWEN, OPUS, HAIKU = "local-qwen3.6-35b-a3b", "claude-opus", "claude-haiku"


@pytest.fixture
def db_path_fixture(tmp_path_factory):
    path = tmp_path_factory.mktemp("db")
    return path


class Factory:
    """A database written job by job, as the runner writes it."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    def project(self, name: str) -> tuple[int, int]:
        project = metrics.upsert_project(self.conn, name)
        return project, metrics.upsert_run(self.conn, project, f"run-{name}")

    def job(
        self,
        where: tuple[int, int],
        card: int | None,
        ticket: int | None,
        role: str,
        agent: str,
        start: str,
        end: str | None,
        outcome: str = "passed",
        *,
        attempt: int = 1,
        cost: float | None = None,
        why: str | None = None,
        picked_why: dict[str, object] | None = None,
    ) -> int:
        job = metrics.start_job(
            self.conn,
            where[1],
            ticket_id=ticket,
            milestone_id=card,
            role=role,
            agent=agent,
            attempt=attempt,
            started=f"2026-10-02T{start}:00+00:00",
            routing_reason=why,
            picked_why=picked_why,
        )
        if end is not None:
            metrics.finish_job(
                self.conn, job, ended=f"2026-10-02T{end}:00+00:00", outcome=outcome, cost_usd=cost
            )
        return job

    def usage_event(
        self,
        agent: str,
        at: str,
        window: str,
        value: float,
        resets_at: str | None = None,
    ) -> None:
        self.conn.execute(
            "INSERT INTO usage_events "
            "(agent, at, kind, window, value, resets_at) VALUES "
            "(?, ?, 'reading', ?, ?, ?)",
            (agent, f"2026-10-02T{at}:00+00:00", window, value, resets_at),
        )


def test_history_names_agents_with_the_overviews_function():
    """f298-F1: one display-name function, not a copy of it."""
    from factory_dashboard import history, queries

    assert vars(history)["display_name"] is queries.display_name
    assert not hasattr(history, "agent_name")


def write_night(conn: sqlite3.Connection) -> dict[str, int]:
    """F123 runs, then F9 of the other project, then F123 again."""
    f = Factory(conn)
    here, there = f.project(PROJECT), f.project(OTHER)
    f123 = metrics.upsert_milestone(conn, here[0], "f123-order", title="Order projects")
    f9 = metrics.upsert_milestone(conn, there[0], "f9-trips", title="Trips by hand")

    drag = metrics.upsert_ticket(
        conn,
        here[0],
        "f123-02-drag",
        milestone_id=f123,
        title="Drag the projects.",
        state="done",
        merged_by=OPUS,
    )
    taken = metrics.upsert_ticket(
        conn, here[0], "f123-03-taken", milestone_id=f123, title="The order is taken."
    )
    trip = metrics.upsert_ticket(conn, there[0], "f9-01-trip", milestone_id=f9, title="Add a trip.")
    ids = {
        "slow": f.job(
            here, f123, drag, "developer", QWEN, "03:00", "04:16", "timeout",
            why="the floor: no cloud agent listed",
            picked_why={
                "sentence": "place 1 on the board",
                "reason": "the floor: no cloud agent listed",
                "passed": [],
            },
        ),
        "probe": f.job(here, None, None, "probe", HAIKU, "04:20", "04:20", cost=0.01),
        "last": f.job(
            here, f123, drag, "last-attempt", OPUS, "04:21", "04:28", attempt=3, cost=0.87
        ),
        "review": f.job(here, f123, None, "review", OPUS, "04:29", "04:43", cost=2.0),
        "next": f.job(here, f123, taken, "developer", QWEN, "04:45", "05:00", "failed"),
        "trip": f.job(there, f9, trip, "lead-ticket", OPUS, "05:10", "05:15", cost=1.0),
        "back": f.job(here, f123, taken, "developer", QWEN, "05:20", None, attempt=2),
    }  # fmt: skip
    queued = metrics.queue_job(conn, here[0], "review", "f123", "its tickets are done", TODAY)
    conn.execute("UPDATE work_queue SET started_job = ? WHERE id = ?", (ids["review"], queued))
    f.usage_event("claude-opus", "02:50", "five_hour", 0.42, "2026-10-02T05:20:00+00:00")
    f.usage_event("claude-opus", "02:50", "seven_day", 0.73)
    conn.commit()
    return ids


@pytest.fixture
def night(tmp_path: Path) -> tuple[TestClient, dict[str, int]]:
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        ids = write_night(conn)
    finally:
        conn.close()
    app = create_app(path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765"), ids


def get(client: TestClient, since: str = TODAY) -> str:
    response = client.get("/history", params={"since": since})
    assert response.status_code == 200
    return str(response.text)


def text(html: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def chapters(html: str) -> list[str]:
    return re.findall(r'<details class="chapter".*?</details>', html, re.S)


def line(html: str, job: int) -> str:
    found = re.search(rf'<div class="job[^"]*"[^>]*id="job-{job}"[^>]*>.*?</div>', html, re.S)
    assert found
    return str(found[0])


def test_chapters_newest_first_a_new_one_when_the_card_changes(night):
    client, _ = night
    heads = [text(c.split("</summary>")[0]) for c in chapters(get(client))]
    assert heads == [
        f"F123 · {PROJECT} Order projects 05:20 → running · 1 ticket · 1 job · $0.00 on Claude",
        f"F9 · {OTHER} Trips by hand 05:10 → 05:15 · 1 ticket · 1 job · $1.00 on Claude",
        f"F123 · {PROJECT} Order projects 03:00 → 05:00 · 2 tickets · 5 jobs · $2.88 on Claude",
    ]


def test_jobs_run_oldest_first_under_their_ticket_the_cards_own_between(night):
    client, ids = night
    oldest = chapters(get(client))[-1]
    order = [int(n) for n in re.findall(r'id="job-(\d+)"', oldest)]
    assert order == [ids[k] for k in ("slow", "probe", "last", "review", "next")]
    names = [text(n) for n in re.findall(r'class="t-name"[^>]*>(.*?)<', oldest)]
    assert names == ["f123-02-drag", "F123's review", "f123-03-taken"]
    assert "Drag the projects." in oldest


def test_a_job_line_says_who_why_and_what_came_of_it(night):
    client, ids = night
    html = get(client)
    slow = line(html, ids["slow"])
    assert text(slow) == (
        "03:00 attempt 1 qwen3.6-35b-a3b ran out of time 76 min ›"
        " why qwen3.6-35b-a3b: the floor: no cloud agent listed"
    )
    assert 'class="who qwen"' in slow
    assert f'href="/jobs/{ids["slow"]}?project={PROJECT}"' in slow
    last = line(html, ids["last"])
    assert text(last) == "04:21 last attempt Opus merged 7 min $0.87 ›"
    review = text(line(html, ids["review"]))
    assert review == "04:29 review Opus passed 14 min $2.00 › queued: its tickets are done"
    assert "lead ticket Opus passed" in text(line(html, ids["trip"]))
    assert "attempt 2 qwen3.6-35b-a3b running" in text(line(html, ids["back"]))
    assert 'class="job small"' in line(html, ids["probe"])


def test_the_stretch_leaves_out_what_ran_before_it(night):
    client, ids = night
    html = get(client, "2026-10-02T05:05:00+00:00")
    assert f'id="job-{ids["trip"]}"' in html
    assert f'id="job-{ids["next"]}"' not in html


def test_a_stretch_with_no_jobs_says_so(night):
    client, _ = night
    html = get(client, "2026-10-02T11:00:00+00:00")
    assert not chapters(html)
    assert "No jobs ran since 02 Oct 11:00." in text(html)


def test_without_a_choice_the_stretch_is_since_the_last_look(night):
    client, ids = night
    client.cookies.set("line_seen", "2026-10-02T05:05:00+00:00")
    html = client.get("/history").text
    assert "since you last looked (05:05)" in html
    assert f'id="job-{ids["trip"]}"' in html
    assert f'id="job-{ids["next"]}"' not in html


@pytest.mark.parametrize(
    ("asked", "sent"),
    [
        ("/timeline", "/history"),
        (f"/timeline?project={OTHER}", f"/history?project={OTHER}"),
        ("/timeline?project=a%26b&run=x", "/history?project=a%26b"),
    ],
)
def test_the_timeline_sends_to_the_history_keeping_the_project(night, asked, sent):
    client, _ = night
    response = client.get(asked, follow_redirects=False)
    assert response.is_redirect
    assert response.headers["location"] == sent


def test_the_menu_shows_history_and_nothing_links_to_the_timeline(night):
    client, _ = night
    html = client.get(f"/history?project={OTHER}").text
    assert (
        f'href="/history?project={OTHER}" aria-current="page"><b>History</b>'
        "<span>what ran, in order, and why</span>"
    ) in html
    assert "/timeline" not in html
    assert "Timeline" not in html


@pytest.mark.parametrize("width", [390, 1280])
def test_the_page_fits_a_phone_and_a_wide_screen(page, night, width):
    client, _ = night
    page.set_viewport_size({"width": width, "height": 900})
    open_page(page, client, f"/history?since={TODAY.replace('+', '%2B')}")
    assert page.locator(".history-page .chapter").count() == 3
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    box = page.locator(".history-page").bounding_box()
    assert box and box["width"] <= 860


def test_a_tickets_first_block_shows_the_start_plate_with_meters_and_why(night):
    client, _ = night
    html = get(client)
    plate_count = len(re.findall(r'class="lbl">When it was picked', html))
    assert plate_count == 3
    # newest chapter first (05:20, 05:10, 03:00)
    assert "When it was picked \u00b7 05:20" in html
    assert "When it was picked \u00b7 05:10" in html
    assert "When it was picked \u00b7 03:00" in html
    # meters with allowance_bar marks
    assert "Claude 5-hour" in html
    assert "42%" in html
    assert "resets 05:20" in html
    assert "Claude week" in html
    assert "73%" in html
    assert "past-mark" in html
    # every plate shows "Why then:" (the old rule only showed it with picked_why)
    assert html.count("Why then:") == 3
    assert html.count("not recorded then") == 2
    assert "the floor: no cloud agent listed" in html
    assert "Passed over:" not in html


def test_the_play_bar_shows_on_the_page(night):
    """F298 D5: Play, ◀ ▶, the speed choices and the readout."""
    client, _ = night
    html = get(client)
    assert 'id="playbar"' in html
    assert 'id="play"' in html
    assert 'id="prev"' in html
    assert 'id="next"' in html
    assert 'id="speed"' in html
    assert 'id="readout"' in html
    assert 'id="playbar"' not in get(client, "2026-10-02T11:00:00+00:00")  # nothing to play


def test_the_speed_select_has_two_x_one_half_x(night):
    client, _ = night
    html = get(client)
    assert 'value="750">2×</option>' in html
    assert 'value="1500" selected>1×</option>' in html
    assert 'value="3000">½×</option>' in html


def ringed(page) -> list[str]:
    return list(page.eval_on_selector_all(".job.now-ring", "found => found.map(j => j.id)"))


@pytest.fixture
def playing(page, tmp_path):
    """The History of a night with a job of the evening before, on a phone, the clock held."""
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        ids = write_night(conn)
        project = metrics.upsert_project(conn, PROJECT)
        ids["eve"] = metrics.start_job(
            conn, metrics.upsert_run(conn, project, f"run-{PROJECT}"), ticket_id=None,
            milestone_id=metrics.upsert_milestone(conn, project, "f7-eve", title="The evening"),
            role="review", agent=OPUS, attempt=2, started="2026-10-01T22:30:00+00:00",
        )  # fmt: skip
        metrics.finish_job(conn, ids["eve"], ended="2026-10-01T22:40:00+00:00", outcome="passed")
    finally:
        conn.close()
    app = create_app(path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    page.set_viewport_size({"width": 390, "height": 700})
    page.clock.install()
    open_page(page, client, "/history?since=2026-10-01T20:00:00%2B00:00")
    return page, ids


def test_the_page_opens_at_its_top_with_no_step_on(playing):
    page, _ = playing
    page.clock.run_for(5000)
    assert ringed(page) == []
    assert page.evaluate("window.scrollY") == 0


def test_play_rings_each_job_oldest_first_across_midnight_and_stops_at_the_newest(playing):
    page, ids = playing
    errors: list[object] = []
    page.on("pageerror", lambda error: errors.append(error))
    page.eval_on_selector_all(".chapter", "all => all.forEach(c => { c.open = false; })")
    page.click("#play")
    order = ["eve", "slow", "probe", "last", "review", "next", "trip", "back"]
    for step, name in enumerate(order, 1):
        assert ringed(page) == [f"job-{ids[name]}"]
        assert page.locator("#readout").inner_text().startswith(f"Step {step} of 8 · ")
        assert page.locator(".job.now-ring").is_visible()  # its folded chapter opened
        box = page.locator(".job.now-ring").bounding_box()
        assert box["y"] >= 0 and box["y"] + box["height"] <= 700
        bar = page.locator("#playbar").bounding_box()  # Pause stays in reach
        assert bar["y"] >= 0 and bar["y"] + bar["height"] <= 700
        page.clock.run_for(1500)
    page.clock.run_for(10_000)
    assert ringed(page) == [f"job-{ids['back']}"]
    assert page.locator("#play").inner_text().lower() == "play"
    assert not errors
    page.click("#play")  # from the newest it starts over
    assert ringed(page) == [f"job-{ids['eve']}"]


def test_pause_and_the_steps_stop_playing_and_the_speed_changes_it_at_once(playing):
    page, ids = playing
    page.click("#next")
    assert page.locator("#readout").inner_text() == (
        f"Step 1 of 8 · 22:30 · F7 · {PROJECT} · review Opus passed 10 min ›"
    )
    page.click("#play")
    assert ringed(page) == [f"job-{ids['slow']}"]
    page.select_option("#speed", "750")
    page.clock.run_for(800)
    assert ringed(page) == [f"job-{ids['probe']}"]
    page.click("#play")  # pause
    page.clock.run_for(5000)
    assert ringed(page) == [f"job-{ids['probe']}"]
    page.click("#play")
    page.click("#prev")
    page.clock.run_for(5000)
    assert ringed(page) == [f"job-{ids['probe']}"]
    page.click("#prev")
    page.click("#prev")
    page.click("#prev")  # stays on the oldest
    assert ringed(page) == [f"job-{ids['eve']}"]


def test_passed_over_lines_show_project_when_different(night, db_path_fixture):
    """f298-08: 'Passed over' lines show the project name when it is another project's."""
    _client, _ = night
    # add a second project for the test
    db_path = db_path_fixture / "metrics.sqlite"
    conn = metrics.open_db(db_path)
    try:
        second = metrics.upsert_project(conn, "test-project")
        metrics.upsert_run(conn, second, "run-test")
        m2 = metrics.upsert_milestone(conn, second, "f2-test", title="Test card")
        t2 = metrics.upsert_ticket(conn, second, "f2-01-t", milestone_id=m2, title="Test ticket")
        job_id = metrics.start_job(
            conn,
            metrics.upsert_run(conn, second, "run-test"),
            ticket_id=t2,
            milestone_id=m2,
            role="developer",
            agent=QWEN,
            attempt=1,
            started="2026-10-02T06:00:00+00:00",
            picked_why={
                "sentence": "place 1 on the board",
                "reason": "the floor: no cloud agent listed",
                "passed": [
                    {
                        "project": PROJECT,
                        "kind": "review",
                        "subject": "f8-02-thing",
                        "waits": "waits for f8-01-other",
                    },
                    {
                        "project": OTHER,
                        "kind": "review",
                        "subject": "f8-03-thing2",
                        "waits": "waits for f8-04-other2",
                    },
                ],
            },
        )  # fmt: skip
        metrics.finish_job(conn, job_id, ended="2026-10-02T06:10:00+00:00", outcome="passed")
    finally:
        conn.close()
    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    c = TestClient(app, base_url="http://127.0.0.1:8765")
    html = c.get("/history", params={"since": TODAY}).text
    passed_text = re.search(r"Passed over:.*?</div>", html, re.S)
    assert passed_text
    assert f"{PROJECT}/ f8-02-thing (waits for f8-01-other)" in passed_text[0]
    assert f"{OTHER}/ f8-03-thing2 (waits for f8-04-other2)" in passed_text[0]


def test_history_with_since_in_the_future_answers_200_and_uses_last_look(night):
    """f298-09: /history with a since in the future falls back to the last look."""
    future = datetime(2026, 10, 3, 0, 0, tzinfo=UTC)
    client, _ = night
    response = client.get("/history", params={"since": future.isoformat()})
    assert response.status_code == 200
    assert "since you last looked" in text(response.text)
