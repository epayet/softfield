"""The History page (F298 D1, D2, f298-02): the chosen stretch card by card, newest first."""

import re
import sqlite3
from datetime import UTC, datetime
from html import unescape
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from factory_dashboard.app import create_app
from factory_dashboard.web import get_now
from runner import metrics
from tests.factory_dashboard.conftest import OTHER, PROJECT, open_page
from tests.factory_dashboard.test_meters import assert_green_pace, assert_yellow_pace

NOW = datetime(2026, 10, 2, 12, 0, tzinfo=UTC)
TODAY = "2026-10-02T00:00:00+00:00"
QWEN, OPUS, HAIKU = "local-qwen3.6-35b-a3b", "claude-opus", "claude-haiku"
ORDER = "Your board's order, the lead and developers alike"
PACE_KEY = (
    "pace that day, its flag green 15 points or more under it;"
    " past it on Claude's week, lead tickets go after the developers'"
)
KEPT_5H = "kept back from here: the 5-hour's last 25% for you"
KEPT_WEEK = "kept back from here: the week's last 30% for planning and reviews"
KEPT_KEY = f"{KEPT_5H}, the week's last 30% for planning and reviews"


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
                "sentence": ORDER,
                "reason": "place 2, developer ticket",
                "passed": [],
            },
        ),
        "probe": f.job(here, None, None, "probe", HAIKU, "04:20", "04:20", cost=0.01),
        "last": f.job(
            here, f123, drag, "last-attempt", OPUS, "04:21", "04:28", attempt=3, cost=0.87,
            why="two attempts failed",
        ),
        "review": f.job(here, f123, None, "review", OPUS, "04:29", "04:43", cost=2.0),
        "next": f.job(
            here, f123, taken, "developer", QWEN, "04:45", "05:00", "failed",
            picked_why={"reason": "place 3, developer ticket", "passed": []},  # no sentence
        ),
        "trip": f.job(
            there, f9, trip, "lead-ticket", OPUS, "05:10", "05:15", cost=1.0,
            picked_why={
                "sentence": ORDER,
                "reason": "place 4, lead ticket",
                "passed": [
                    {"project": there_name, "kind": "ticket", "subject": "f8-02-thing",
                     "waits": "waits for f8-01-other"}
                    for there_name in (OTHER, PROJECT)
                ],
            },
        ),
        "back": f.job(here, f123, taken, "developer", QWEN, "05:20", None, attempt=2),
    }  # fmt: skip
    queued = metrics.queue_job(conn, here[0], "review", "f123", "its tickets are done", TODAY)
    conn.execute("UPDATE work_queue SET started_job = ? WHERE id = ?", (ids["review"], queued))
    f.usage_event("claude-opus", "02:50", "five_hour", 0.42, "2026-10-02T05:20:00+00:00")
    f.usage_event("claude-opus", "02:50", "seven_day", 0.73, "2026-10-02T05:05:00+00:00")
    f.usage_event("copilot-auto", "01:00", "month", 0.4, "2026-11-01T00:00:00+00:00")
    f.usage_event("claude-sonnet", "05:06", "five_hour", 0.96, "2026-10-02T05:20:00+00:00")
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
    # a chapter has folds inside: cut at the next chapter, the last one at the page's script
    parts = html.split('<details class="chapter"')[1:]
    return ['<details class="chapter"' + part.split("<script>")[0] for part in parts]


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


def test_jobs_run_newest_first_under_their_ticket_the_cards_own_between(night):
    client, ids = night
    html = get(client)
    order = [int(n) for n in re.findall(r'id="job-(\d+)"', html)]
    started = ("slow", "probe", "last", "review", "next", "trip", "back")
    assert order == [ids[k] for k in reversed(started)]
    oldest = chapters(html)[-1]
    names = [text(n) for n in re.findall(r'class="t-name"[^>]*>(.*?)<', oldest)]
    assert names == ["f123-03-taken", "f123-02-drag"]  # none over the card's own review
    assert oldest.index("Drag the projects.") < oldest.index(f'id="job-{ids["last"]}"')
    assert "data-t=" not in html


def test_a_job_line_says_who_why_and_what_came_of_it(night):
    client, ids = night
    html = get(client)
    slow = line(html, ids["slow"])
    assert text(slow) == "03:00 attempt 1 qwen3.6-35b-a3b ran out of time 76 min ›"
    assert 'class="who qwen"' in slow
    assert f'href="/jobs/{ids["slow"]}?project={PROJECT}"' in slow
    last = line(html, ids["last"])
    assert text(last) == "04:21 last attempt Opus merged 7 min $0.87 ›"
    review = text(line(html, ids["review"]))
    assert review == "04:29 review Opus passed 14 min $2.00 ›"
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


@pytest.mark.parametrize("asked", [{}, {"since": "2026-10-03T00:00:00Z"}, {"since": "not a time"}])
def test_without_a_past_time_chosen_the_stretch_is_since_the_last_look(night, asked):
    client, ids = night
    client.cookies.set("line_seen", "2026-10-02T05:05:00+00:00")
    html = client.get("/history", params=asked).text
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
    if width == 390:
        assert page.locator(".page-plate").bounding_box()["height"] <= 72


def folds(html: str) -> list[tuple[str, str]]:
    """Each fold's text by its ticket, or else by the oldest job of its block ("job-4")."""
    found: list[tuple[str, str]] = []
    for part in html.split('<div class="ticket">')[1:]:
        fold = re.search(r'<details class="fold">.*?</details>', part, re.S)
        if not fold:
            continue
        assert '<div class="job' not in part[fold.start() :].split("</details>")[0]
        name = re.search(r'class="t-name"[^>]*>(.*?)<', part[: fold.start()])
        jobs = re.findall(r'id="(job-\d+)"', part[: fold.start()])
        found.append((unescape(name[1]) if name else jobs[-1], text(fold[0])))
    return found


def plates(html: str) -> dict[str, str]:
    """As ``folds``, one a key."""
    found = folds(html)
    assert len(dict(found)) == len(found), "a second fold"
    return dict(found)


def test_every_ticket_has_one_closed_fold_with_its_pick_and_every_reason(night):
    """f298-11: under the oldest job; f123-03 also ran at 05:20, with nothing to say."""
    client, ids = night
    html = get(client)
    assert 'class="route' not in html
    assert not re.search(r'<details class="fold"[^>]*\bopen\b', html)
    # the week resets at 05:05, so these picks are in its last 10%; the month began that day
    meters = (
        "Claude 5-hour 42% · resets 05:20 Claude week 73% · last 10% Copilot month 40% · pace 15%"
        f" {KEPT_KEY}"
    )
    assert plates(html) == {
        "f123-02-drag": f"When it was picked · 03:00 {meters} Why then: place 2, developer ticket"
        f" The order then: {ORDER}"
        " last attempt · why Opus: two attempts failed"
        " attempt 1 · why qwen3.6-35b-a3b: the floor: no cloud agent listed",
        # the card's own review has no name over it
        f"job-{ids['review']}": f"When it was picked · 04:29 {meters} Why then: not recorded then"
        " review · queued: its tickets are done",
        "f123-03-taken": f"When it was picked · 04:45 {meters} Why then: place 3, developer ticket",
        # the week had reset at 05:05 with no reading since
        "f9-01-trip": "When it was picked · 05:10 Claude 5-hour 96% · resets 05:20"
        f" Copilot month 40% · pace 15% {KEPT_5H}"
        f" Why then: place 4, lead ticket The order then: {ORDER}"
        " Passed over: f8-02-thing (waits for f8-01-other),"
        f" {PROJECT} f8-02-thing (waits for f8-01-other)",
    }


def test_the_pace_post_is_explained_once_at_the_foot(night):
    """F440 D4: several picks have a post, and the page says what it is once, after them all."""
    client, _ = night
    html = get(client)
    assert sum(" · pace 15%" in fold for _, fold in folds(html)) > 1
    assert text(html).count(PACE_KEY) == 1
    assert html.count('class="k-pace"') == 1
    assert html.rindex('<details class="fold">') < html.index('class="k-pace"')


def test_the_page_opens_with_the_plate_and_its_note(night):
    client, _ = night
    html = get(client)
    plate = re.search(r'<div class="page-plate">(.*?)</p>\s*</div>', html, re.S)
    assert plate
    assert text(plate[1]) == "History newest first · what ran, in order, and why"
    assert html.count("<h1") == 1


def test_a_block_with_reasons_and_no_plate_folds_them_under_why_this_agent(tmp_path):
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        ids = write_night(conn)
        conn.execute(
            "UPDATE jobs SET routing_reason = 'the same again' WHERE id = ?", (ids["back"],)
        )
        project = metrics.upsert_project(conn, PROJECT)
        queued = metrics.queue_job(conn, project, "review", "f123", "asked again", TODAY)
        conn.execute("UPDATE work_queue SET started_job = ? WHERE id = ?", (ids["back"], queued))
        conn.commit()
    finally:
        conn.close()
    app = create_app(path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    found = folds(get(TestClient(app, base_url="http://127.0.0.1:8765")))
    assert found[0] == (
        "f123-03-taken",
        "Why this agent attempt 2 · queued: asked again · why qwen3.6-35b-a3b: the same again",
    )
    assert [key for key, _ in found].count("f123-03-taken") == 2


def test_the_plate_moves_to_the_first_job_the_stretch_shows(night):
    client, _ = night
    found = plates(get(client, "2026-10-02T05:05:00+00:00"))
    assert list(found) == ["f123-03-taken", "f9-01-trip"]
    # its 5-hour window resets at 05:20, as the job starts
    assert found["f123-03-taken"] == (
        "When it was picked · 05:20 Copilot month 40% · pace 15% Why then: not recorded then"
    )


def test_the_plates_meters_take_the_overviews_colours(night):
    client, _ = night
    _, trip, oldest = chapters(get(client))
    bars = r'<span class="(\S+)" style="width:(\d+)%"'
    assert re.findall(bars, trip) == [("nearly-out", "96"), ("under-mark", "40")]
    first = oldest.split('<div class="start">')[-1]  # the oldest block's, at the bottom
    assert re.findall(bars, first) == [
        ("under-mark", "42"), ("past-mark", "73"), ("under-mark", "40"),
    ]  # fmt: skip


def picks(
    tmp_path: Path,
    readings: list[tuple[str, str, float, str | None]],
    starts: list[str],
    since: str = TODAY,
    now: datetime = NOW,
) -> str:
    """The History of one card with a ticket picked at each of ``starts`` (ISO times), after
    ``readings``: agent, window, value, reset."""
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        project, run = Factory(conn).project(PROJECT)
        card = metrics.upsert_milestone(conn, project, "f5-first", title="The first")
        for agent, window, value, resets in readings:
            metrics.add_usage_event(
                conn, agent, since, "reading", window=window, value=value, resets_at=resets
            )
        for n, start in enumerate(starts):
            ticket = metrics.upsert_ticket(conn, project, f"f5-0{n}", milestone_id=card, title="T.")
            metrics.start_job(
                conn, run, ticket_id=ticket, milestone_id=card, role="developer", agent=QWEN,
                attempt=1, started=start,
            )  # fmt: skip
        conn.commit()
    finally:
        conn.close()
    app = create_app(path, PROJECT)
    app.dependency_overrides[get_now] = lambda: now
    return get(TestClient(app, base_url="http://127.0.0.1:8765"), since)


def open_picks(page, tmp_path: Path) -> None:
    """The History of ``picks`` in the browser."""
    app = create_app(tmp_path / "factory-metrics.sqlite", PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    open_page(page, client, f"/history?since={quote(TODAY)}")


def test_each_pick_has_the_pace_of_its_own_time_and_a_yellow_flag(page, tmp_path):
    """1 and 5 points under the pace: a normal pace, so no stripes (f476)."""
    html = picks(
        tmp_path,
        [("claude-opus", "seven_day", 0.20, "2026-10-08T00:00:00+00:00")],
        ["2026-10-02T02:00:00+00:00", "2026-10-02T11:00:00+00:00"],
    )
    found = plates(html)
    assert "Claude week 20% · pace 21% " in found["f5-00"]
    assert "Claude week 20% · pace 25% " in found["f5-01"]
    assert 'class="pace" style="left:21%"' in html and 'class="pace" style="left:25%"' in html
    assert "over-pace" not in html and "Claude over pace" not in html
    assert "under-pace" not in html
    open_picks(page, tmp_path)
    assert_yellow_pace(page, ".history-page .start .meter")


def test_a_pick_under_the_weeks_pace_has_green_stripes_post_and_flag(page, tmp_path):
    """11% used at a 47% pace when picked, 3 days, 7 hours and 12 minutes before the reset."""
    html = picks(
        tmp_path,
        [("claude-opus", "seven_day", 0.11, "2026-10-05T09:12:00+00:00")],
        ["2026-10-02T02:00:00+00:00"],
    )
    assert 'class="under-pace" style="left:calc(11% + 1px);width:36%"' in html
    assert 'class="pace" style="left:47%"' in html
    open_picks(page, tmp_path)
    assert_green_pace(page, ".history-page .start .meter")


def test_a_pick_past_the_weeks_pace_is_striped_and_says_so_on_its_closed_fold(tmp_path):
    """The real pick of 3 December: week 74% used, pace 35%."""
    html = picks(
        tmp_path,
        [
            ("claude-opus", "five_hour", 0.48, "2026-12-03T05:20:00+00:00"),
            ("claude-opus", "seven_day", 0.74, "2026-12-07T16:00:00+00:00"),
        ],
        ["2026-12-03T03:49:00+00:00"],
        since="2026-12-03T00:00:00+00:00",
        now=datetime(2026, 12, 3, 12, 0, tzinfo=UTC),
    )
    assert plates(html)["f5-00"] == (
        "When it was picked · 03:49 · Claude over pace Claude 5-hour 48% · resets 05:20"
        f" Claude week 74% · pace 35% {KEPT_KEY} Why then: not recorded then"
    )
    assert 'class="pace" style="left:35%"' in html
    assert 'class="over-pace" style="left:calc(35% + 1px);width:39%"' in html
    assert html.count('class="pace"') == 1  # the 5-hour has no pace
    assert 'class="k-pace"' in html and 'class="k-mark"' in html


@pytest.mark.parametrize(
    ("window", "resets", "words", "label"),
    [
        ("seven_day", None, "Claude week 74%", "Claude week"),
        ("month", None, "Copilot month 74%", "Copilot month"),
        ("month", "2026-10-03T00:00:00+00:00", "Copilot month 74% · last 10%", "Copilot month"),
    ],
    ids=["week-no-reset", "month-no-reset", "month-last-10"],
)
def test_no_reset_or_the_last_10_percent_has_no_post(tmp_path, window, resets, words, label):
    agent = "claude-opus" if window == "seven_day" else "copilot-auto"
    html = picks(tmp_path, [(agent, window, 0.74, resets)], ["2026-10-02T02:00:00+00:00"])
    kept = f" {KEPT_WEEK}" if label == "Claude week" else ""
    assert plates(html)["f5-00"] == (
        f"When it was picked · 02:00 {words}{kept} Why then: not recorded then"
    )
    assert 'class="pace"' not in html and "over-pace" not in html and "under-pace" not in html
    assert "k-pace" not in html and PACE_KEY not in text(html)  # no post, so nothing to explain


def test_a_plate_with_no_reading_yet_still_says_why(tmp_path):
    path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(path)
    try:
        f = Factory(conn)
        here = f.project(PROJECT)
        card = metrics.upsert_milestone(conn, here[0], "f5-first", title="The first")
        probe = f.job(here, None, None, "probe", HAIKU, "02:00", "02:00")
        f.job(here, card, None, "review", OPUS, "02:01", "02:10",
              picked_why={"sentence": "Your board's order, the lead and developers alike",
                          "reason": "queued jobs go before the tickets", "passed": []})  # fmt: skip
    finally:
        conn.close()
    app = create_app(path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    html = get(TestClient(app, base_url="http://127.0.0.1:8765"))
    # of the review, not of the probe before it
    assert plates(html) == {
        f"job-{probe}": "When it was picked · 02:01 Why then: queued jobs go before the tickets"
        f" The order then: {ORDER}"
    }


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


def shown(page) -> list[int]:
    """How many meters and reason lines can be seen, fold by fold."""
    return [
        sum(part.is_visible() for part in fold.locator(".meter, .reasons li").all())
        for fold in page.locator(".history-page .fold").all()
    ]


def test_the_folds_open_one_at_a_time_and_play_leaves_them_alone(playing):
    page, _ = playing
    closed = shown(page)
    assert len(closed) > 1
    assert not any(closed)
    page.locator(".history-page .fold").nth(0).locator("summary").click()
    opened = shown(page)
    assert opened[0] > 0
    assert not any(opened[1:])
    states = "all => all.map(fold => fold.open)"
    before = page.eval_on_selector_all(".history-page .fold", states)
    page.click("#play")
    page.clock.run_for(20_000)
    assert page.eval_on_selector_all(".history-page .fold", states) == before


@pytest.mark.parametrize("width", [390, 1280])
def test_a_folds_line_is_easy_to_tap_and_the_page_fits_with_all_open(page, night, width):
    client, _ = night
    page.set_viewport_size({"width": width, "height": 900})
    open_page(page, client, f"/history?since={TODAY.replace('+', '%2B')}")
    lines = page.locator(".history-page .fold > summary").all()
    assert lines
    for summary in lines:
        box = summary.bounding_box()
        assert box and box["height"] >= 36
    page.eval_on_selector_all(".fold", "all => all.forEach(fold => { fold.open = true; })")
    assert page.evaluate("document.documentElement.scrollWidth") <= width
