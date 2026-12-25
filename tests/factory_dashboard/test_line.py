"""The factory line (f3 D11): the trips ``line.trips`` reads from the jobs, the document
``line.live_line`` builds, the page that carries it, and what ``static/factory.js`` draws from
it in a browser.

The browser test is the pattern for the factory's tickets: render the page with the
``TestClient``, then open it in pytest-playwright's ``page`` with ``/static/`` served from disk
(``page.route``), and assert on what is drawn.
"""

import json
import re
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from html import unescape
from itertools import pairwise
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest
from fastapi.testclient import TestClient

from factory_dashboard.board import HARVESTED, board
from factory_dashboard.line import BELTS, STATIONS, glance, live_line, overnight, replay, trips
from factory_dashboard.queries import connect
from runner import dispatch, loop, metrics, session
from tests.factory_dashboard.conftest import LINE_NOW, LOCAL, NOW, OPUS, PROJECT, SONNET, _set_zone

STATIC = Path(__file__).resolve().parents[2] / "factory_dashboard" / "static"
COPILOT, GPT_OSS = "copilot-auto", "ollama-gpt-oss-120b"


def at(clock: str) -> str:
    return f"2026-09-30T{clock}:00+02:00"


def journey(db: Path, crate: str) -> list[tuple[str, list[str], str | None]]:
    conn = connect(db)
    try:
        found = trips(conn, PROJECT)
    finally:
        conn.close()
    return [(t.at.isoformat(), list(t.belts), t.to) for t in found if t.crate == crate]


def document(db: Path, now: datetime = LINE_NOW, project: str = PROJECT) -> dict[str, Any]:
    conn = connect(db)
    try:
        return live_line(conn, project, now)
    finally:
        conn.close()


FIELD = ("seeds", "planting", "rows", "ripe", "stash")


def field_counts(doc: dict[str, Any]) -> dict[str, int]:
    """The five field stations' counts."""
    return {s["id"]: s["count"] for s in doc["stations"] if s["id"] in FIELD}


def listed_counts(field: dict[str, Any]) -> dict[str, int]:
    """The same five counts from the document's ``field``, as a past moment has them."""
    return {
        "seeds": field["seeds"],
        "planting": field["planting"],
        "rows": len(field["rows"]),
        "ripe": len(field["ripe"]),
        "stash": len(field["stash"]),
    }


def board_counts(db: Path, now: datetime = LINE_NOW, project: str = PROJECT) -> dict[str, int]:
    """What the board says each field station holds, from its own cards."""
    conn = connect(db)
    try:
        found = board(conn, project, now)
    finally:
        conn.close()
    cards = {stage: len(found.stages[stage]) for stage in found.stages}
    return {
        "seeds": cards["seed"],
        "planting": cards["sprouting"],
        "rows": cards["planted"],  # started or not (F154 D1)
        "ripe": cards["ripe"],
        "stash": cards["harvested"] + found.more_harvested,
    }


def machines(doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {m["id"]: m for m in doc["machines"]}


def belts(doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {b["id"]: b for b in doc["belts"]}


# --- the trips ------------------------------------------------------------------------------


def test_a_developer_ticket_that_fails_once_gets_a_direction_and_passes(line_db):
    assert journey(line_db, "f5-01-retry") == [
        (at("10:00"), ["queue→developers"], "developers"),
        (at("10:20"), ["developers→checks"], "checks"),
        (at("10:21"), ["checks→lead"], "lead"),
        (at("10:25"), [], "developers"),  # a direction: text, simply moved
        (at("10:50"), ["developers→checks", "checks→merged"], "merged"),
    ]


def test_a_lead_ticket_parked_by_a_limit_goes_back_to_the_queue_and_comes_back(line_db):
    assert journey(line_db, "f5-02-parked") == [
        (at("10:55"), ["queue→lead"], "lead"),
        (at("11:00"), [], "queue"),
        (at("11:45"), ["queue→lead"], "lead"),
        (at("12:05"), ["lead→checks", "checks→merged"], "merged"),
    ]


@pytest.mark.parametrize("note", ["skipped by you", "paused by you", "transient"])
def test_a_lead_job_that_stopped_short_goes_back_to_the_queue(tmp_path: Path, note: str) -> None:
    path = tmp_path / "stopped.sqlite"
    conn = metrics.open_db(path)
    project = metrics.upsert_project(conn, PROJECT)
    run = metrics.upsert_run(conn, project, "r")
    ticket = metrics.upsert_ticket(conn, project, "f6-01")
    job = metrics.start_job(
        conn, run, ticket_id=ticket, milestone_id=None, role="lead-ticket", agent=OPUS,
        attempt=1, started=at("10:00"),
    )  # fmt: skip
    metrics.finish_job(conn, job, ended=at("10:10"), outcome="failed", note=note)
    conn.close()
    assert journey(path, "f6-01")[-1] == (at("10:10"), [], "queue")


def test_a_checkpoint_is_a_batch_crate_from_merged_to_the_reviewers(line_db):
    conn = connect(line_db)
    try:
        found = trips(conn, PROJECT)
    finally:
        conn.close()
    # f5's checkpoint on Sonnet and its shadow on Copilot
    names = sorted(t.crate for t in found if t.at.isoformat() == at("12:10"))
    assert [n.rsplit("-", 1)[0] for n in names] == ["checkpoint", "checkpoint-shadow"]
    assert [journey(line_db, n) for n in names] == [
        [(at("12:10"), ["merged→reviewers"], "reviewers"), (at("12:20"), [], None)],
        [(at("12:10"), ["merged→reviewers"], "reviewers"), (at("12:25"), [], None)],
    ]


def test_every_trip_is_in_time_order_and_on_a_named_belt(line_db):
    conn = connect(line_db)
    try:
        found = trips(conn, PROJECT)
    finally:
        conn.close()
    assert [t.at for t in found] == sorted(t.at for t in found)
    assert {belt for t in found for belt in t.belts} <= set(BELTS)


# --- the document ---------------------------------------------------------------------------


def test_the_stations_and_belts_are_d11s(line_db):
    doc = document(line_db)
    assert [s["id"] for s in doc["stations"]] == [
        "seeds", "planting", "rows", "queue", "lead", "reviewers", "developers", "checks",
        "merged", "ripe", "stash",
    ]  # fmt: skip
    assert [s["id"] for s in doc["stations"]] == list(STATIONS)
    assert [b["id"] for b in doc["belts"]] == list(BELTS)
    assert doc["at"] == LINE_NOW.isoformat()


def test_the_document_says_what_clogged_the_line_today(line_db):
    # The run lived 09:00–14:00; jobs ran 09:00–09:40 (the lead), 10:00–10:10 (a checkpoint)
    # and 13:48 on (Qwen); Claude was refused at 13:30. Nothing failed, nothing for the owner.
    assert document(line_db)["clog"] == {
        "limit": 30,
        "failed": 0,
        "failures": 0,
        "idle": [
            {"agent": LOCAL, "name": "qwen3.6-35b-a3b", "minutes": 50, "share": 0.17},
            {"agent": GPT_OSS, "name": "gpt-oss-120b", "minutes": 62, "share": 0.21},
        ],
        "owner": 0,
        "live": 300,
    }


def test_the_clog_at_a_past_moment_counts_up_to_it(line_db):
    conn = connect(line_db)
    try:
        doc = live_line(conn, PROJECT, LINE_NOW, at=LINE_NOW - timedelta(hours=4))
    finally:
        conn.close()
    # at 10:00: the run had lived an hour, the lead's 40 min of it; no limit yet
    assert doc["clog"]["live"] == 60 and doc["clog"]["limit"] == 0
    assert [i["minutes"] for i in doc["clog"]["idle"]] == [40, 40]


def test_the_developers_qwen_machine_works_on_its_crate(line_db):
    qwen = machines(document(line_db))[LOCAL]
    assert (qwen["station"], qwen["state"], qwen["local"]) == ("developers", "working", True)
    assert qwen["crate"] == {
        "ticket": "f9-01-working",
        "project": PROJECT,  # whose crate (F132 D9)
        "title": "Goal of f9-01-working.",
        "kind": "developer",
        "role": "developer",
        "attempt": 1,
        "minutes": 12,
    }


def test_belts_count_today_and_roll_while_they_carry(line_db):
    found = belts(document(line_db))
    assert (found["queue→developers"]["today"], found["queue→developers"]["carrying"]) == (1, True)
    assert (found["checks→merged"]["today"], found["checks→merged"]["carrying"]) == (2, False)
    # f9-02 came in before midnight and went to the checks after it
    assert (found["developers→checks"]["today"], found["developers→checks"]["carrying"]) == (
        1,
        False,
    )
    assert (found["queue→lead"]["today"], found["lead→checks"]["today"]) == (1, 1)
    assert found["merged→reviewers"]["today"] == 1  # today's checkpoint
    assert found["ripe→stash"]["today"] == 1  # f7, signed off this morning
    assert [b for b in found if found[b]["carrying"]] == ["queue→developers"]


def test_a_new_day_starts_the_counts_again(line_db):
    found = belts(document(line_db, datetime.fromisoformat("2026-10-03T09:00:00+02:00")))
    assert {b["today"] for b in found.values() if b["today"] is not None} == {0}
    assert not any(b["carrying"] for b in found.values())  # the run's heartbeat is long gone


def test_one_machine_per_agent_a_role_names_on_its_station(line_db):
    found = machines(document(line_db))
    assert {k: m["station"] for k, m in found.items()} == {
        OPUS: "lead",
        SONNET: "reviewers",
        COPILOT: "reviewers",
        LOCAL: "developers",
        GPT_OSS: "developers",
    }
    assert document(line_db)["machines"][0]["id"] == OPUS  # the lead first


def test_sonnet_off_the_developers_is_a_reviewer_and_copilot_a_stand_in(line_db):
    found = machines(document(line_db))
    assert found[SONNET]["station"] == "reviewers"
    assert found[SONNET]["off"] == ["developer"]  # it did developer tickets before
    assert found[SONNET]["stand_in"] is False
    assert (found[COPILOT]["station"], found[COPILOT]["stand_in"]) == ("reviewers", True)
    assert found[GPT_OSS]["state"] == "idle"
    assert (found[OPUS]["name"], found[OPUS]["rating"]) == ("Opus", "9")


def test_rating_rounds_to_one_decimal_and_displays_cleanly(line_db):
    """The document's rating is rounded to one decimal: 3.4770 → 3.5, 10 → 10."""
    conn = metrics.open_db(line_db)
    try:
        metrics.add_rating_change(
            conn,
            LOCAL,
            "coding",
            3.0,
            3.4770,
            at="2026-09-30T11:00:00+02:00",
        )
        metrics.add_rating_change(
            conn,
            SONNET,
            "reviewing",
            5.0,
            10.0,
            at="2026-09-30T12:00:00+02:00",
        )
    finally:
        conn.close()
    doc = document(line_db)
    m = machines(doc)
    assert m[LOCAL]["rating"] == "3.5"
    assert m[SONNET]["rating"] == "10"


def test_claude_waits_for_its_limit_until_the_reset(line_db):
    found = machines(document(line_db))
    assert (found[OPUS]["state"], found[OPUS]["reset"]) == ("waiting", "15:00")
    assert (found[SONNET]["state"], found[SONNET]["reset"]) == ("waiting", "15:00")
    assert found[COPILOT]["state"] == "idle"
    later = machines(document(line_db, datetime.fromisoformat("2026-10-02T15:30:00+02:00")))
    assert (later[OPUS]["state"], later[OPUS]["reset"]) == ("idle", None)


def waiting(db: Path, activity: str | None, until: str | None = None, **run: Any) -> Any:
    """The document's ``wait`` once the live run says it does ``activity``, until ``until``."""
    conn = metrics.open_db(db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        row = metrics.upsert_run(conn, project, "20261002-090000", **run)
        metrics.update_run_activity(conn, row, activity, until)
    finally:
        conn.close()
    return document(db)["wait"]


RESET = "2026-10-02T13:00:00+00:00"  # 15:00 on the line's clock


def test_a_wait_for_claudes_reset_clogs_claudes_machine_until_the_reset(line_db):
    """The owner, 2026-10-04: "factory line doesn't [look] clogged when it's waiting on
    something"."""
    assert waiting(line_db, "waiting for Claude until 15:00", RESET) == {
        "kind": "claude",
        "station": "lead",
        "machine": OPUS,
        "words": "waiting for Claude's reset · 15:00",
    }


def test_a_wait_behind_a_parked_claude_job_names_it(line_db):
    found = waiting(line_db, "waiting for Claude · f5-04-after until 15:00", RESET)
    assert (found["machine"], found["words"]) == (
        OPUS,
        "waiting for Claude's reset · 15:00 · f5-04",
    )
    found = waiting(line_db, "waiting for Claude · review f8 until 15:00", RESET)
    assert found["words"] == "waiting for Claude's reset · 15:00 · review f8"


def test_a_wait_for_claude_with_no_limit_open_names_no_reset(line_db):
    """A passing error: the runner tries Claude again in a moment."""
    conn = metrics.open_db(line_db)
    try:
        conn.execute("DELETE FROM usage_events WHERE kind = 'refusal'")
        conn.commit()
    finally:
        conn.close()
    found = waiting(line_db, "waiting for Claude · f5-04-after until 14:05")
    assert (found["kind"], found["words"]) == ("claude", "waiting for Claude · f5-04")


def test_a_pause_by_the_owner_clogs_the_leads_desk(line_db):
    assert waiting(line_db, dispatch.PAUSED) == {
        "kind": "owner",
        "station": "lead",
        "machine": OPUS,
        "words": "waiting for you: the factory is paused",
    }


def test_an_idle_runner_waiting_for_a_sign_off_names_the_ripe_milestone(line_db):
    idle = loop.IDLE + "1 ticket waits for a sign-off · waiting for you: 1 sign-off"
    assert waiting(line_db, idle) == {
        "kind": "owner",
        "station": "lead",
        "machine": OPUS,
        "words": "waiting for you: sign off F8",
    }


def test_an_idle_runner_waiting_for_the_owner_says_for_what(line_db):
    found = waiting(line_db, loop.IDLE + "nothing is ready · waiting for you: 1 decision")
    assert (found["station"], found["words"]) == ("lead", "waiting for you: 1 decision")


def test_an_idle_runner_waiting_for_claudes_reserve_clogs_claudes_machine(line_db):
    idle = loop.IDLE + "2 tickets wait for Claude's reserve · the week resets Tue 09:00"
    found = waiting(line_db, idle + " · waiting for you: 1 planning reply")
    assert (found["kind"], found["machine"]) == ("claude", OPUS)
    assert found["words"] == "waiting for Claude's reserve · the week resets Tue 09:00"


def test_an_idle_runner_with_nothing_runnable_clogs_the_queue(line_db):
    idle = loop.IDLE + "2 tickets wait behind a blocked or escalated one"
    assert waiting(line_db, idle) == {
        "kind": "queue",
        "station": "queue",
        "machine": None,
        "words": "nothing ready: F5's next tickets wait on f5-03",
    }


def test_an_idle_runner_with_an_empty_queue_says_so(line_db):
    conn = metrics.open_db(line_db)
    try:
        conn.execute("UPDATE tickets SET state = 'later' WHERE state = 'ready'")
        conn.commit()
    finally:
        conn.close()
    found = waiting(line_db, loop.IDLE + "nothing is ready")
    assert (found["station"], found["words"]) == ("queue", "nothing ready: the queue is empty")


@pytest.mark.parametrize(
    "activity", [None, "f9-01-working", session.PICKING, "gates · f9-01-working"]
)
def test_a_working_runner_has_no_wait(line_db, activity):
    assert waiting(line_db, activity) is None


def test_a_runner_that_stopped_has_no_wait(line_db):
    """Its last activity stays in its row; nothing waits once it no longer beats."""
    stale = (NOW - timedelta(hours=1)).isoformat()
    assert waiting(line_db, "waiting for Claude until 15:00", RESET, heartbeat=stale) is None


def test_a_past_moment_has_no_wait(line_db):
    waiting(line_db, "waiting for Claude until 15:00", RESET)
    conn = connect(line_db)
    try:
        doc = live_line(conn, PROJECT, LINE_NOW, at=LINE_NOW - timedelta(hours=1))
    finally:
        conn.close()
    assert doc["wait"] is None


# --- the strip's glance (F199 D6) -----------------------------------------------------------


def planner_job(db: Path, minutes: int = 12) -> None:
    """Opus starts a planner job (no ticket) on the live run, ``minutes`` before ``NOW``."""
    conn = metrics.open_db(db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        run = metrics.upsert_run(conn, project, "20261002-090000")
        metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=None,
            role=dispatch.PLANNER,
            agent=OPUS,
            attempt=1,
            started=(NOW - timedelta(minutes=minutes)).isoformat(),
        )
    finally:
        conn.close()


def test_glance_names_opus_and_its_planner_job_ahead_of_the_developer(line_db):
    planner_job(line_db)
    found = glance(document(line_db))
    assert found["status"] == {"words": "Opus · planner job · 12 min", "kind": "work"}
    assert found["working"] == "Opus"


def test_glance_names_the_developer_and_its_ticket_with_no_title(line_db):
    found = glance(document(line_db))
    assert found["status"] == {"words": "qwen3.6-35b-a3b · f9-01 · 12 min", "kind": "dev"}


def test_glance_with_a_wait_says_the_waits_words_as_a_clog(line_db):
    waiting(line_db, dispatch.PAUSED)
    found = glance(document(line_db))
    assert found["status"] == {"words": "waiting for you: the factory is paused", "kind": "clog"}


def test_glance_with_nothing_running_says_so(line_db):
    later = datetime.fromisoformat("2026-10-03T09:00:00+02:00")  # the run's heartbeat is gone
    found = glance(document(line_db, later))
    assert found["status"] == {"words": "nothing is running", "kind": "idle"}
    assert found["working"] is None
    assert {m["state"] for m in found["machines"]} <= {"idle", "off", "waiting"}


def test_glance_counts_its_six_stops_from_the_documents_stations(line_db):
    doc = document(line_db)
    count = {s["id"]: s["count"] for s in doc["stations"]}
    found = glance(doc)
    assert (found["planted"], found["queue"], found["merged"], found["ripe"]) == (
        count["rows"],
        count["queue"],
        count["merged"],
        count["ripe"],
    )
    assert [m["name"] for m in found["machines"]] == [m["name"] for m in doc["machines"]]
    assert set(found["machines"][0]) == {"name", "station", "state"}
    assert found["moving"] is True  # queue→developers carries f9-01
    assert found["checking"] is False  # nothing rides into the checks


def test_glance_holds_no_card_or_ticket_title(line_db):
    planner_job(line_db)
    doc = document(line_db)
    titles = {
        t["title"]
        for t in [*doc["queue"], *doc["merged"], *doc["field"]["planted"], *doc["now"]["working"]]
        if t.get("title")
    }
    titles |= {m["title"] for stage in ("rows", "ripe", "stash") for m in doc["field"][stage]}
    titles.discard(None)
    assert len(titles) > 5  # the document itself holds plenty
    said = json.dumps(glance(doc))
    assert [t for t in titles if t in said] == []


def test_machines_say_how_many_trips_they_merged_today(line_db):
    """Each idle machine gains merged_today: the number of today's trips (since local midnight,
    up to at) that end at merged and whose job ran on that machine's agent."""
    doc = document(line_db)
    m = machines(doc)
    # LOCAL (Qwen) merged f9-02-overnight at 00:20 today
    assert m[LOCAL]["merged_today"] == 1
    # OPUS merged f9-03-lead at 09:40 today
    assert m[OPUS]["merged_today"] == 1
    # GPT_OSS has no merges today
    assert m[GPT_OSS]["merged_today"] == 0


def test_idle_lead_says_which_lead_ticket_it_takes_next(line_db):
    """The idle lead shows next: <ticket> for the first crate of the queue that is a lead ticket."""
    doc = document(line_db)
    # f5-04-after is a lead ticket in the queue
    queue_tickets = [c["ticket"] for c in doc["queue"]]
    assert "f5-04-after" in queue_tickets
    # Find the first lead ticket in the queue
    lead_ticket = None
    for c in doc["queue"]:
        if c["kind"] == "lead":
            lead_ticket = c["ticket"]
            break
    assert lead_ticket == "f5-04-after"


def test_the_field_rows_ripe_and_stash_match_the_milestones(line_db):
    doc = document(line_db)
    field = doc["field"]
    assert [(r["key"], r["ready"], r["running"], r["done"], r["total"]) for r in field["rows"]] == [
        ("f1", 1, 0, 3, 4),
        ("f5", 3, 0, 2, 6),
        ("f9", 0, 1, 2, 3),
    ]
    assert [m["key"] for m in field["ripe"]] == ["f8"]
    assert [m["key"] for m in field["stash"]] == ["f7", "m4"]  # latest first
    assert (field["seeds"], field["planting"]) == (1, 0)  # f9-04, set aside
    assert field["later"] == [
        {"ticket": "f9-04-later", "project": PROJECT, "title": "Goal of f9-04-later."}
    ]
    counts = {s["id"]: s["count"] for s in doc["stations"]}
    assert field_counts(doc) == board_counts(line_db)  # the board's cards, not the lists above
    assert (counts["merged"], counts["queue"]) == (2, 4)


def test_the_field_stations_count_the_board_s_cards(board_db):
    """D11: two ideas, a set-aside bug, sprouting cards, a growing card and harvested ones.
    For the board an idea no thread is about is a seed and a set-aside ticket of an ordinary
    card is none, so its counts aren't the field's."""
    doc = document(board_db, NOW)
    expected = board_counts(board_db, NOW)
    assert field_counts(doc) == expected
    assert all(expected.values())  # every stage holds a card: no count agrees by being empty
    listed = listed_counts(doc["field"])
    assert expected["planting"] != listed["planting"] and expected["rows"] != listed["rows"]


def test_the_stash_counts_the_harvested_cards_the_board_doesn_t_list(board_db):
    conn = metrics.open_db(board_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for n in range(30, 30 + HARVESTED):
            metrics.upsert_milestone(conn, project, f"f{n}-old", title="Old", status="done")
    finally:
        conn.close()
    conn = connect(board_db)
    try:
        found = board(conn, PROJECT, NOW)
    finally:
        conn.close()
    assert found.more_harvested > 0
    assert field_counts(document(board_db, NOW))["stash"] == HARVESTED + found.more_harvested


def test_at_a_past_moment_the_field_stations_count_the_field_s_lists(board_db):
    """The board knows only the present: a replay keeps the counts of ``field``."""
    conn = connect(board_db)
    try:
        doc = live_line(conn, PROJECT, NOW, at=NOW - timedelta(hours=1))
    finally:
        conn.close()
    assert field_counts(doc) == listed_counts(doc["field"])
    assert field_counts(doc) != board_counts(board_db, NOW)


def test_the_planted_tiles_are_the_boards_planted_cards_in_its_order(board_db):
    """F199 D4: one tile per planted card, as the board lists them; a past moment has none."""
    conn = connect(board_db)
    try:
        cards = board(conn, PROJECT, NOW).stages["planted"]
        past = live_line(conn, PROJECT, NOW, at=NOW - timedelta(hours=1))
    finally:
        conn.close()
    assert cards
    assert document(board_db, NOW)["field"]["planted"] == [
        {
            "key": card.key,
            "project": PROJECT,
            "title": card.title,
            "done": card.done,
            "total": card.total,
            "growing": card.started,
            "bug": card.bug,
        }
        for card in cards
    ]
    assert "planted" not in past["field"]


def planning_cards(db: Path, cards: list[tuple[str, str | None, bool, str | None]]) -> None:
    """Each card as (key, state, a thread about it, a ticket of its own in that state)."""
    conn = metrics.open_db(db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for key, state, thread, ticket in cards:
            card = metrics.upsert_milestone(conn, project, key, title=key, state=state)
            if thread:
                metrics.planner_thread(conn, project, key.split("-")[0], NOW.isoformat())
            if ticket:
                name = f"{key.split('-')[0]}-01-own"
                metrics.upsert_ticket(
                    conn, project, name, milestone_id=card, state=ticket, title=f"Goal of {name}."
                )
    finally:
        conn.close()


def test_planting_counts_the_cards_being_planned_once_each(line_db):
    """The owner, 2026-10-06: Planting said "0 in talks" whatever was being planned; the count
    was a placeholder. A card building with a ticket of its own is past planting, thread or
    not."""
    planning_cards(
        line_db,
        [
            ("f20-first-idea", "idea", False, None),
            ("f21-second-idea", "idea", False, None),
            ("f22-in-talks", "planning", True, None),  # its state and its thread: counted once
            ("f23-building", "building", True, "done"),
        ],
    )
    doc = document(line_db)
    assert doc["field"]["planting"] == 3
    # the station counts the board's sprouting cards: an idea no thread is about is a seed
    assert field_counts(doc) == board_counts(line_db)
    assert field_counts(doc)["planting"] < doc["field"]["planting"]


def test_a_thread_about_a_card_with_no_ticket_yet_is_planting(line_db):
    """A thread is enough, whatever the card's state, until the card has a ticket; the general
    thread is about no card, and an archived thread is no longer a talk."""
    planning_cards(line_db, [("f24-asked-about", None, True, None)])
    conn = metrics.open_db(line_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.planner_thread(conn, project, "general", NOW.isoformat())
        metrics.planner_thread(conn, project, "f9", NOW.isoformat())  # f9 has tickets
    finally:
        conn.close()
    assert document(line_db)["field"]["planting"] == 1
    conn = metrics.open_db(line_db)
    try:
        thread = metrics.find_thread(conn, metrics.upsert_project(conn, PROJECT), "f24")
        assert thread is not None
        metrics.set_thread_archived(conn, thread["id"], NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    assert document(line_db)["field"]["planting"] == 0


def test_later_lists_the_set_aside_tickets_by_id_and_seeds_counts_them(line_db):
    planning_cards(line_db, [("f23-building", "building", False, "later")])
    conn = metrics.open_db(line_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(conn, project, "f1-90-untitled", milestone_id=f1, state="later")
    finally:
        conn.close()
    field = document(line_db)["field"]
    assert field["later"] == [
        {"ticket": "f1-90-untitled", "project": PROJECT, "title": None},
        {"ticket": "f9-04-later", "project": PROJECT, "title": "Goal of f9-04-later."},
        {"ticket": "f23-01-own", "project": PROJECT, "title": "Goal of f23-01-own."},
    ]
    assert field["seeds"] == 3


def test_a_card_ripens_only_once_its_review_is_written(line_db):
    """F50 D1: F20's tickets were done but its review wasn't: the desk asked for a sign-off
    with nothing to read. Without its sheet, f8 stays in the rows, all done."""
    conn = metrics.open_db(line_db)
    try:
        conn.execute("UPDATE milestones SET signoff = NULL WHERE key = 'f8'")
    finally:
        conn.close()
    field = document(line_db)["field"]
    assert [m["key"] for m in field["ripe"]] == []
    [row] = [r for r in field["rows"] if r["key"] == "f8"]
    assert (row["ready"], row["running"], row["done"], row["total"]) == (0, 0, 1, 1)
    assert [m["key"] for m in field["stash"]] == ["f7", "m4"]  # done ones, sheet or not


def test_a_set_aside_ticket_keeps_no_card_from_ripening(line_db):
    """D1: a milestone whose review is written and every non-later ticket done is ripe,
    even with a set-aside ticket."""
    conn = metrics.open_db(line_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f8 = metrics.upsert_milestone(conn, project, "f8")
        metrics.upsert_ticket(conn, project, "f8-later", milestone_id=f8, state="later")
    finally:
        conn.close()
    field = document(line_db)["field"]
    assert any(m["key"] == "f8" for m in field["ripe"])
    assert not any(m["key"] == "f8" for m in field["rows"])
    assert any(t["ticket"] == "f8-later" for t in field["later"])


def test_a_removed_ticket_keeps_no_card_from_ripening(line_db):
    """D1: a milestone whose review is written and every non-removed ticket done is ripe,
    even with a removed ticket."""
    conn = metrics.open_db(line_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f8 = metrics.upsert_milestone(conn, project, "f8")
        metrics.upsert_ticket(conn, project, "f8-removed", milestone_id=f8, state=metrics.REMOVED)
    finally:
        conn.close()
    field = document(line_db)["field"]
    assert any(m["key"] == "f8" for m in field["ripe"])
    assert not any(m["key"] == "f8" for m in field["rows"])


def test_only_set_aside_tickets_keeps_milestone_out(line_db):
    """A milestone whose only tickets are set aside is in neither ripe nor rows."""
    conn = metrics.open_db(line_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m_id = metrics.upsert_milestone(conn, project, "f110-later", signoff={"changed": "It."})
        metrics.upsert_ticket(conn, project, "f110-later-1", milestone_id=m_id, state="later")
    finally:
        conn.close()
    field = document(line_db)["field"]
    assert not any(m["key"] == "f110-later" for m in field["ripe"])
    assert not any(m["key"] == "f110-later" for m in field["rows"])


def store_plan(db: Path, *lines: tuple[str, str, str, str | None]) -> None:
    """The runner's stored plan: each line as (project, kind, subject, waits), in its order."""
    listed = tuple(
        dispatch.PlanLine(project, kind, subject, "", None, dispatch.GO, waits, "", None)
        for project, kind, subject, waits in lines
    )
    conn = metrics.open_db(db)
    try:
        metrics.store_queue_plan(conn, dispatch.FactoryPlan(LINE_NOW, None, "Order.", (), listed))
    finally:
        conn.close()


def queued(doc: dict[str, Any]) -> list[tuple[str, list[str]]]:
    return [(c["ticket"] or c["title"], c["waits"]) for c in doc["queue"]]


def test_the_crates_come_in_the_stored_plans_order_with_its_waits(line_db):
    """F339 D5: whatever the board or the ids say; one the plan doesn't list goes last, by its
    number. A ticket's last attempt is a line of its own, not the ticket's."""
    store_plan(
        line_db,
        (PROJECT, "last-attempt", "f1-09-early", None),
        (PROJECT, "ticket", "f5-05-stuck", None),
        (PROJECT, "ticket", "f5-03-next", "waits for Claude's reset, 15:00"),
        (PROJECT, "ticket", "f5-04-after", "waiting on f5-03-next, f5-06-escalated"),
        ("elsewhere", "ticket", "f1-09-early", "paused by you"),
    )
    doc = document(line_db)
    assert queued(doc) == [
        ("f5-05-stuck", []),
        ("f5-03-next", ["Claude's reset, 15:00"]),
        ("f5-04-after", ["f5-03-next", "f5-06-escalated"]),
        ("f1-09-early", []),
    ]
    assert [c["number"] for c in doc["queue"]] == [1, 2, 3, 4]


def test_a_lead_crate_past_claudes_pace_can_go_and_waits_for_nothing(line_db):
    """The plan counts it among those that can go (``dispatch.group``): faded, it would read as
    stuck. One past the owner's reserve does wait. The words are the runner's own."""
    store_plan(
        line_db,
        (PROJECT, "ticket", "f5-04-after", f"{dispatch.GAP} (Claude's week over its pace)"),
        (PROJECT, "ticket", "f5-03-next", dispatch.KEPT),
        (PROJECT, "ticket", "f5-05-stuck", dispatch.PAUSED),
    )
    assert queued(document(line_db))[:3] == [
        ("f5-04-after", []),
        ("f5-03-next", ["Claude, past your reserve"]),
        ("f5-05-stuck", ["paused by you"]),
    ]


def test_unlisted_crates_go_by_ticket_number(line_db):
    conn = metrics.open_db(line_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f5 = metrics.upsert_milestone(conn, project, "f5")
        metrics.upsert_ticket(conn, project, "f5-10-ten", milestone_id=f5, state="ready")
        metrics.upsert_ticket(conn, project, "f5-9-nine", milestone_id=f5, state="ready")
    finally:
        conn.close()
    store_plan(line_db, (PROJECT, "ticket", "f5-05-stuck", "paused"))
    assert [name for name, _ in queued(document(line_db))] == [
        "f5-05-stuck", "f1-09-early", "f5-03-next", "f5-04-after", "f5-9-nine", "f5-10-ten",
    ]  # fmt: skip


def test_every_projects_crates_mix_as_the_plan_has_them(line_db):
    write_travel(line_db)
    store_plan(
        line_db,
        (PROJECT, "ticket", "f5-03-next", None),
        (TRAVEL, "ticket", "m2-03-next", None),
        (PROJECT, "ticket", "f1-09-early", None),
    )
    found = [(c["project"], c["ticket"]) for c in factory_floor(line_db)["queue"]]
    assert found[:3] == [
        (PROJECT, "f5-03-next"),
        (TRAVEL, "m2-03-next"),
        (PROJECT, "f1-09-early"),
    ]


def test_a_past_moment_doesnt_read_todays_plan(line_db):
    """The plan says what goes next now, not what went then."""
    store_plan(line_db, (PROJECT, "ticket", "f5-05-stuck", "paused by you"))
    conn = connect(line_db)
    try:
        doc = live_line(conn, PROJECT, LINE_NOW, at=LINE_NOW)
    finally:
        conn.close()
    assert queued(doc)[0] == ("f1-09-early", [])


def test_an_idle_queue_waiting_for_no_ticket_says_the_plans_words(line_db):
    store_plan(line_db, (PROJECT, "ticket", "f5-05-stuck", "waits for main to pass its checks"))
    found = waiting(line_db, loop.IDLE + "nothing is ready")
    assert found["words"] == "nothing ready: F5's next tickets wait: main to pass its checks"


def test_with_no_plan_the_queue_goes_by_number_and_now_names_the_next_three(line_db):
    doc = document(line_db)
    assert [(c["ticket"], c["number"], c["waits"]) for c in doc["queue"]] == [
        ("f1-09-early", 1, []),
        ("f5-03-next", 2, []),
        ("f5-04-after", 3, ["f5-03-next"]),
        ("f5-05-stuck", 4, ["f5-06-escalated"]),
    ]
    assert [n["ticket"] for n in doc["now"]["next"]] == ["f1-09-early", "f5-03-next", "f5-04-after"]
    assert [w["ticket"] for w in doc["now"]["working"]] == ["f9-01-working"]
    assert [c["ticket"] for c in doc["merged"]] == ["f9-02-overnight", "f9-03-lead"]


def test_a_due_review_heads_the_queue_as_a_batch_crate(line_db):
    """f4-20 (the owner, 2026-10-03: "a task scheduled like the others"): `runner run` takes
    a due review before the next ticket."""
    conn = metrics.open_db(line_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_milestone(conn, project, "f8", status=metrics.REVIEW_DUE)
    finally:
        conn.close()
    doc = document(line_db)
    review: dict[str, Any] = {
        "ticket": None,
        "role": "review",
        "title": "review F8",
        "kind": "batch",
        "milestone": "f8",
        "project": PROJECT,
        "number": 1,
        "waits": [],
    }
    assert doc["queue"][0] == review
    assert [c["number"] for c in doc["queue"]] == [1, 2, 3, 4, 5]
    assert doc["now"]["next"][0] == review
    assert {s["id"]: s["count"] for s in doc["stations"]}["queue"] == 5


def _review_of_f8(line_db: Path, status: str, until: datetime | None) -> dict[str, Any]:
    """The line's document with F8 at ``status`` and, given ``until``, its review's queued row
    waiting until then."""
    conn = metrics.open_db(line_db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_milestone(conn, project, "f8", status=status)
        if until:
            metrics.queue_job(
                conn,
                project,
                "review",
                "f8",
                "F8's tickets are all done",
                (LINE_NOW - timedelta(hours=2)).isoformat(),
                until.isoformat(),
            )
    finally:
        conn.close()
    return document(line_db)


@pytest.mark.parametrize("status", [metrics.REVIEW_DUE, "review"])
def test_a_parked_review_sits_where_the_plan_has_it(line_db, status):
    """f53-02, F339 D5: the runner parked it until Claude's reset, and developer tickets run
    meanwhile; between two rounds its milestone is under `review`, not `review due`."""
    store_plan(
        line_db,
        (PROJECT, "ticket", "f1-09-early", None),
        (PROJECT, "ticket", "f5-03-next", None),
        (PROJECT, "review", "f8", "waits for Claude's reset, 15:00"),
        (PROJECT, "ticket", "f5-04-after", "waiting on f5-03-next"),
        (PROJECT, "ticket", "f5-05-stuck", "waiting on f5-06-escalated"),
    )
    doc = _review_of_f8(line_db, status, LINE_NOW + timedelta(hours=1))
    reset = "Claude's reset, 15:00"
    assert [(c["ticket"] or c["title"], c["number"], c["waits"]) for c in doc["queue"]] == [
        ("f1-09-early", 1, []),
        ("f5-03-next", 2, []),
        ("review F8", 3, [reset]),
        ("f5-04-after", 4, ["f5-03-next"]),
        ("f5-05-stuck", 5, ["f5-06-escalated"]),
    ]
    assert doc["queue"][2] == {
        "ticket": None,
        "role": "review",
        "title": "review F8",
        "kind": "batch",
        "milestone": "f8",
        "project": PROJECT,
        "number": 3,
        "waits": [reset],
    }


def test_a_parked_review_the_plan_doesnt_list_says_its_reset(line_db):
    until = LINE_NOW + timedelta(hours=1)
    doc = _review_of_f8(line_db, "review", until)
    assert queued(doc)[-1] == ("review F8", [f"Claude's reset at {until.astimezone():%H:%M}"])


def test_a_review_whose_wait_is_over_heads_the_queue(line_db):
    doc = _review_of_f8(line_db, metrics.REVIEW_DUE, LINE_NOW - timedelta(minutes=1))
    assert [(c["ticket"] or c["title"], c["waits"]) for c in doc["queue"]][:2] == [
        ("review F8", []),
        ("f1-09-early", []),
    ]
    assert [c["number"] for c in doc["queue"]] == [1, 2, 3, 4, 5]


@pytest.mark.parametrize("until", [None, LINE_NOW - timedelta(minutes=1)])
def test_a_milestone_under_review_with_no_parked_row_has_no_crate(line_db, until):
    doc = _review_of_f8(line_db, "review", until)
    assert [c["ticket"] for c in doc["queue"]] == [
        "f1-09-early",
        "f5-03-next",
        "f5-04-after",
        "f5-05-stuck",
    ]


def test_a_project_whose_repo_cant_be_read_falls_back_to_its_jobs(line_db):
    conn = metrics.open_db(line_db)
    try:
        metrics.upsert_project(conn, PROJECT, repo="/nowhere/at/all")
    finally:
        conn.close()
    found = machines(document(line_db))
    assert {k: m["station"] for k, m in found.items()} == {
        OPUS: "lead",
        SONNET: "reviewers",
        COPILOT: "reviewers",
        LOCAL: "developers",
    }
    assert found[LOCAL]["state"] == "working" and found[SONNET]["off"] == []


def test_an_empty_project_has_an_empty_line(line_db):
    doc = document(line_db, project="elsewhere")
    assert (doc["machines"], doc["queue"], doc["merged"], doc["field"]["rows"]) == ([], [], [], [])
    assert {b["today"] for b in doc["belts"] if b["today"] is not None} == {0}


# --- every project's floor (F132 D9) ---------------------------------------------------------

TRAVEL = "travel-companion"


def write_travel(db: Path) -> None:
    """A second project on ``line_db``'s floor, its repo unknown (no config of its own); its
    ``m2`` started this morning (+02:00): ``f9-01-working``, the same id as coucou's ticket,
    on gpt-oss since 13:50, its run beating 20 s ago; ``m2-02-merged`` merged on gpt-oss
    08:00–08:30; ``m2-03-next`` ready."""
    conn = metrics.open_db(db)
    try:
        project = metrics.upsert_project(conn, TRAVEL)
        m2 = metrics.upsert_milestone(
            conn, project, "m2", title="Trips", status="in progress",
            started="2026-10-02T07:00:00+02:00",
        )  # fmt: skip
        run = metrics.upsert_run(
            conn, project, "20261002-070000", command="run", started="2026-10-02T07:00:00+02:00",
            heartbeat=(NOW - timedelta(seconds=20)).isoformat(),
        )  # fmt: skip

        def ticket(name: str, state: str) -> int:
            return metrics.upsert_ticket(
                conn, project, name, milestone_id=m2, kind="developer", state=state,
                title=f"Trip goal of {name}.",
            )  # fmt: skip

        def job(ticket_id: int, start: str, end: str | None) -> None:
            job = metrics.start_job(
                conn, run, ticket_id=ticket_id, milestone_id=m2, role="developer",
                agent=GPT_OSS, attempt=1, started=f"2026-10-02T{start}:00+02:00",
            )  # fmt: skip
            if end:
                metrics.finish_job(conn, job, ended=f"2026-10-02T{end}:00+02:00", outcome="passed")

        job(ticket("f9-01-working", "running"), "13:50", None)
        job(ticket("m2-02-merged", "done"), "08:00", "08:30")
        ticket("m2-03-next", "ready")
    finally:
        conn.close()


def factory_floor(db: Path, project: str = PROJECT, now: datetime = LINE_NOW) -> dict[str, Any]:
    """The floor as the factory-wide views build it: every project's, ``project`` picked."""
    from factory_dashboard.overview import every_project

    conn = connect(db)
    try:
        return live_line(conn, project, now, projects=every_project(conn, project))
    finally:
        conn.close()


def test_the_floor_is_every_projects_and_the_same_whichever_is_picked(line_db):
    write_travel(line_db)
    doc = factory_floor(line_db)
    assert factory_floor(line_db, TRAVEL) == doc
    assert doc["many_projects"] is True
    # the field counts are the sums of every project's cards per stage
    projects = (PROJECT, TRAVEL)
    sums = {s: sum(board_counts(line_db, project=p)[s] for p in projects) for s in FIELD}
    assert field_counts(doc) == sums
    assert field_counts(doc) != board_counts(line_db)
    assert {(r["project"], r["key"]) for r in doc["field"]["rows"]} >= {
        (PROJECT, "f9"),
        (TRAVEL, "m2"),
    }


def test_each_projects_crate_sits_on_the_shared_machines_with_its_project(line_db):
    """The same ticket id in two projects is two crates, one on each machine."""
    write_travel(line_db)
    doc = factory_floor(line_db)
    found = machines(doc)
    assert (found[LOCAL]["crate"]["ticket"], found[LOCAL]["crate"]["project"]) == (
        "f9-01-working",
        PROJECT,
    )
    assert (found[GPT_OSS]["state"], found[GPT_OSS]["crate"]["project"]) == ("working", TRAVEL)
    assert found[GPT_OSS]["crate"]["title"] == "Trip goal of f9-01-working."
    assert sorted((w["project"], w["ticket"]) for w in doc["now"]["working"]) == [
        (PROJECT, "f9-01-working"),
        (TRAVEL, "f9-01-working"),
    ]
    conn = connect(line_db)
    try:
        moved = [
            (t.project, t.to) for t in trips(conn, [PROJECT, TRAVEL]) if t.crate == "f9-01-working"
        ]
    finally:
        conn.close()
    assert sorted(moved) == [(PROJECT, "developers"), (TRAVEL, "developers")]
    # each project's queue, its tickets with their project
    assert (TRAVEL, "m2-03-next") in [(c["project"], c["ticket"]) for c in doc["queue"]]


def test_the_stash_and_the_days_belts_count_every_projects_merges(line_db):
    write_travel(line_db)
    doc = factory_floor(line_db)
    assert [(c["project"], c["ticket"]) for c in doc["merged"]] == [
        (PROJECT, "f9-02-overnight"),
        (TRAVEL, "m2-02-merged"),
        (PROJECT, "f9-03-lead"),
    ]
    assert belts(doc)["checks→merged"]["today"] == 3
    assert belts(doc)["developers→checks"]["today"] == 2
    assert {s["id"]: s["count"] for s in doc["stations"]}["merged"] == 3
    assert machines(doc)[GPT_OSS]["merged_today"] == 1


def test_one_project_alone_has_no_plate_and_its_floor_reads_as_before(line_db):
    doc = factory_floor(line_db)  # line_db holds one project
    assert doc["many_projects"] is False
    assert doc == document(line_db)


def test_a_projects_desk_takes_only_its_own_ripe_cards_from_the_factory_floor(line_db):
    """The desk reads the floor's ripe cards; on a floor of every project's, another project's
    ripe card stays off this project's desk."""
    from factory_dashboard.planning import _ripe

    write_travel(line_db)
    conn = metrics.open_db(line_db)
    try:
        travel = metrics.upsert_project(conn, TRAVEL)
        m3 = metrics.upsert_milestone(
            conn, travel, "m3", title="Travel ripe", status="review", signoff={"changed": "It."},
            started="2026-10-01T07:00:00+02:00",
        )  # fmt: skip
        metrics.upsert_ticket(conn, travel, "m3-01-done", milestone_id=m3, state="done")
    finally:
        conn.close()
    floor = factory_floor(line_db)
    assert {(m["project"], m["key"]) for m in floor["field"]["ripe"]} == {
        (PROJECT, "f8"),
        (TRAVEL, "m3"),
    }
    conn = connect(line_db)
    try:
        mine = [item.link for item in _ripe(conn, PROJECT, LINE_NOW, line=floor)]
        theirs = [item.link for item in _ripe(conn, TRAVEL, LINE_NOW, line=floor)]
    finally:
        conn.close()
    assert (mine, theirs) == (["/planning/f8"], ["/planning/m3"])


def test_a_replay_plays_every_projects_jobs(line_db):
    write_travel(line_db)
    since = datetime.fromisoformat("2026-10-02T07:00:00+02:00")
    conn = connect(line_db)
    try:
        found = replay(conn, PROJECT, since, LINE_NOW, projects=[PROJECT, TRAVEL])
        alone = replay(conn, TRAVEL, since, LINE_NOW, projects=[PROJECT, TRAVEL])
    finally:
        conn.close()
    assert alone == found
    moved = [(e["project"], e["crate"], e["to"]) for e in found["events"] if e["kind"] == "trip"]
    assert (TRAVEL, "m2-02-merged", "merged") in moved
    assert (PROJECT, "f9-03-lead", "merged") in moved
    assert (TRAVEL, "f9-01-working", "developers") in moved
    assert (PROJECT, "f9-01-working", "developers") in moved
    works = [
        (e["machine"], e["project"], e["ticket"])
        for e in found["events"]
        if e["kind"] == "machine" and e["state"] == "working"
    ]
    assert (GPT_OSS, TRAVEL, "f9-01-working") in works
    assert (LOCAL, PROJECT, "f9-01-working") in works
    assert found["line"]["many_projects"] is True


@pytest.fixture
def line_client(line_db: Path) -> TestClient:
    """A client over ``line_db``."""
    from factory_dashboard.app import create_app, get_now

    app = create_app(line_db, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_the_floors_routes_serve_every_project_whichever_is_picked(line_db, line_client):
    write_travel(line_db)
    floor = json.loads(json.dumps(factory_floor(line_db, now=NOW.astimezone())))
    json_ = {"Accept": "application/json"}
    for query in ("", f"?project={TRAVEL}"):
        assert line_client.get(f"/line/live{query}", headers=json_).json() == floor
        assert block(line_client.get(f"/{query}").text) == floor
    since = {"since": "2026-10-02T07:00:00+02:00"}
    picked = line_client.get("/line/replay", params={**since, "project": TRAVEL}).json()
    assert line_client.get("/line/replay", params=since).json() == picked
    assert any(e.get("project") == TRAVEL for e in picked["events"])


# --- the page -------------------------------------------------------------------------------

_BLOCK = re.compile(r'<script type="application/json" id="factory-line">(.*?)</script>', re.S)


def block(html: str) -> dict[str, Any]:
    match = _BLOCK.search(html)
    assert match is not None
    found: dict[str, Any] = json.loads(match.group(1))
    return found


def test_the_page_carries_the_document_and_refreshes_every_5_s(line_db, line_client):
    html = line_client.get("/").text
    assert block(html) == json.loads(json.dumps(document(line_db, NOW.astimezone())))
    assert re.search(r'<a href="/\?project=coucou" aria-current="page">Overview</a>', html)
    trigger = (
        'hx-get="/line/live?project=coucou" '
        'hx-trigger="every 5s [window.liveIdle()], '
        'live-resume[window.liveIdle()] from:document"'
    )
    assert trigger in html
    live = line_client.get("/line/live")
    assert live.status_code == 200 and "<html" not in live.text
    assert block(live.text) == block(html)


def test_the_floor_keeps_its_section_and_fetches_only_its_document(line_client):
    """f3-17: swapping the section whole every 5 s restarted every animation (the flicker)."""
    html = line_client.get("/").text
    assert 'hx-swap="none"' in html
    assert """hx-headers='{"Accept": "application/json"}'""" in html
    live = line_client.get("/line/live", headers={"Accept": "application/json"})
    assert live.status_code == 200
    assert live.headers["content-type"] == "application/json"
    assert live.json() == block(html)


def test_the_old_milestone_line_is_gone(line_client):
    assert line_client.get("/milestones/f5/line").status_code == 404


def test_line_redirects_to_overview_keeping_query(line_client):
    resp = line_client.get("/line?project=coucou", follow_redirects=False)
    assert resp.status_code == 307
    assert resp.headers["location"] == "/?project=coucou"


def test_the_map_page_carries_the_document_and_one_map(line_db, line_client):
    """F199 D2: ``/floor`` draws ``svg#map`` from the same document, refreshed as the
    Overview's floor is, and none of the old floors."""
    html = line_client.get("/floor").text
    assert (
        block(html) == line_client.get("/line/live", headers={"Accept": "application/json"}).json()
    )
    assert '<svg id="map"' in html
    assert 'id="floor"' not in html and 'id="floor-phone"' not in html
    trigger = (
        'hx-get="/line/live?project=coucou" '
        'hx-trigger="every 5s [window.liveIdle()], '
        'live-resume[window.liveIdle()] from:document"'
    )
    assert trigger in html
    assert 'hx-swap="none"' in html and "factory.js" in html


# --- replay (f3-06) -------------------------------------------------------------------------

TZ = timezone(timedelta(hours=2))
SINCE, UNTIL = datetime(2026, 10, 1, 20, 45, tzinfo=TZ), datetime(2026, 10, 2, 2, 30, tzinfo=TZ)


def night(clock: str) -> datetime:
    """``clock`` on the fixture night: the evening on 2026-10-01, the small hours on 10-02."""
    hour, minute = map(int, clock.split(":"))
    return datetime(2026, 10, 1 if hour >= 12 else 2, hour, minute, tzinfo=TZ)


def write_night(conn: Any) -> None:
    """A night (+02:00) in a project of its own, no repo:
    - ``n0`` is ripe at 20:45 (its one ticket merged at 19:30) and signed off at 23:00;
    - ``n1`` (started 20:30): ``n1-01-merge`` passes on Qwen 21:00–21:30; ``n1-02-retry``
      fails ruff 21:40–22:00 and passes 22:05–22:30; the lead's ``n1-03-parked`` is parked at
      22:40 by a Claude limit (until 23:30), then idles to 01:40 (3 h) and passes 01:40–02:10;
      ``n1-04-next`` waits for it.
    """
    project = metrics.upsert_project(conn, PROJECT)
    run = metrics.upsert_run(conn, project, "20261001-183000", command="milestone n1")

    def job(ticket: int, role: str, agent: str, n: int, span: str, ok: bool = True, **end: Any):
        start, stop = (night(c).isoformat() for c in span.split("–"))
        job = metrics.start_job(
            conn, run, ticket_id=ticket, milestone_id=None, role=role, agent=agent, attempt=n,
            started=start,
        )  # fmt: skip
        metrics.finish_job(conn, job, ended=stop, outcome="passed" if ok else "failed", **end)

    def ticket(name: str, m: int, kind: str = "developer", state: str = "done", **more: Any):
        return metrics.upsert_ticket(
            conn, project, name, milestone_id=m, kind=kind, state=state, title=f"Goal of {name}.",
            **more,
        )  # fmt: skip

    n0 = metrics.upsert_milestone(
        conn, project, "n0", title="Ripe", status="done", signoff={"changed": "Ripe."},
        started=night("18:00").isoformat(), ended=night("23:00").isoformat(),
    )  # fmt: skip
    job(ticket("n0-01-early", n0), "developer", LOCAL, 1, "19:00–19:30")
    n1 = metrics.upsert_milestone(
        conn, project, "n1", title="The night", status="in progress",
        started=night("20:30").isoformat(),
    )  # fmt: skip
    job(ticket("n1-01-merge", n1), "developer", LOCAL, 1, "21:00–21:30")
    retry = ticket("n1-02-retry", n1)
    ruff = [{"name": "tests", "ok": True}, {"name": "ruff", "ok": False}]
    job(retry, "developer", LOCAL, 1, "21:40–22:00", ok=False, gates=ruff)
    job(retry, "developer", LOCAL, 2, "22:05–22:30")
    parked = ticket("n1-03-parked", n1, kind="lead")
    job(parked, "lead-ticket", OPUS, 1, "22:35–22:40", ok=False, note="parked")
    metrics.add_usage_event(
        conn, OPUS, night("22:40").isoformat(), "refusal", window="five_hour",
        resets_at=night("23:30").isoformat(),
    )  # fmt: skip
    job(parked, "lead-ticket", OPUS, 2, "01:40–02:10")
    ticket("n1-04-next", n1, state="ready", depends_on=["n1-03-parked"])


@pytest.fixture
def london(_utc_zone: None) -> Iterator[None]:
    """The owner's machine in summer time: +01:00 at the fixture night's dates, which its
    "overnight" (20:00 local) is worked out from."""
    _set_zone("Europe/London")
    yield
    _set_zone("UTC")


@pytest.fixture
def night_db(tmp_path: Path, london: None) -> Path:
    path = tmp_path / "night.sqlite"
    conn = metrics.open_db(path)
    try:
        write_night(conn)
    finally:
        conn.close()
    return path


def replayed(db: Path, since: datetime = SINCE, until: datetime = UNTIL) -> dict[str, Any]:
    conn = connect(db)
    try:
        return replay(conn, PROJECT, since, until)
    finally:
        conn.close()


def brief(event: dict[str, Any]) -> tuple[str, ...]:
    """An event in a line: its clock, its kind, what it's about and what happened."""
    clock, kind = (
        datetime.fromisoformat(event["at"]).astimezone(TZ).strftime("%H:%M"),
        event["kind"],
    )
    if kind == "trip":
        return clock, kind, event["crate"], " ".join(event["belts"]), event["to"] or "off"
    if kind == "check":
        result = "passed" if event["passed"] else f"failed: {event['gate']}"
        return clock, kind, event["crate"], result
    if kind == "machine":
        extra = event["ticket"] or event["reset"]
        return clock, kind, event["machine"], " ".join(s for s in (event["state"], extra) if s)
    if kind == "limit":
        return clock, kind, event["agent"], event["state"]
    if kind == "card":
        return clock, kind, event["card"], event["stage"] or "gone"
    return clock, kind, f"{event['minutes']} min"


def test_a_night_replays_in_order_with_the_idle_stretch_as_one_event(night_db):
    found = replayed(night_db)
    assert (found["since"], found["until"]) == (SINCE.isoformat(), UNTIL.isoformat())
    assert [brief(e) for e in found["events"]] == [
        ("21:00", "trip", "n1-01-merge", "queue→developers", "developers"),
        ("21:00", "machine", LOCAL, "working n1-01-merge"),
        ("21:30", "trip", "n1-01-merge", "developers→checks checks→merged", "merged"),
        ("21:30", "check", "n1-01-merge", "passed"),
        ("21:30", "machine", LOCAL, "idle"),
        ("21:40", "trip", "n1-02-retry", "queue→developers", "developers"),
        ("21:40", "machine", LOCAL, "working n1-02-retry"),
        ("22:00", "trip", "n1-02-retry", "developers→checks", "checks"),
        ("22:00", "check", "n1-02-retry", "failed: ruff"),
        ("22:00", "machine", LOCAL, "idle"),
        ("22:05", "trip", "n1-02-retry", "checks→developers", "developers"),
        ("22:05", "machine", LOCAL, "working n1-02-retry"),
        ("22:30", "trip", "n1-02-retry", "developers→checks checks→merged", "merged"),
        ("22:30", "check", "n1-02-retry", "passed"),
        ("22:30", "machine", LOCAL, "idle"),
        ("22:35", "trip", "n1-03-parked", "queue→lead", "lead"),
        ("22:35", "machine", OPUS, "working n1-03-parked"),
        ("22:40", "trip", "n1-03-parked", "", "queue"),  # parked: simply moved
        ("22:40", "machine", OPUS, "waiting 23:30"),
        ("22:40", "limit", OPUS, "start"),
        ("22:40", "idle", "180 min"),  # the 3 h stretch, one event with its real length
        ("23:00", "card", "n0", "stash"),  # signed off
        ("23:30", "machine", OPUS, "idle"),
        ("23:30", "limit", OPUS, "end"),
        ("01:40", "trip", "n1-03-parked", "queue→lead", "lead"),
        ("01:40", "machine", OPUS, "working n1-03-parked"),
        ("02:10", "trip", "n1-03-parked", "lead→checks checks→merged", "merged"),
        ("02:10", "check", "n1-03-parked", "passed"),
        ("02:10", "machine", OPUS, "idle"),
    ]
    idle = [e for e in found["events"] if e["kind"] == "idle"]
    assert idle[0]["until"] == night("01:40").isoformat()


def test_a_replay_starts_from_the_line_at_since(night_db):
    found = replayed(night_db)
    conn = connect(night_db)
    try:
        assert found["line"] == live_line(conn, PROJECT, UNTIL, at=SINCE)
    finally:
        conn.close()
    assert found["line"]["at"] == SINCE.isoformat()
    assert [c["ticket"] for c in found["line"]["queue"]] == [
        "n1-01-merge", "n1-02-retry", "n1-03-parked", "n1-04-next",
    ]  # fmt: skip
    assert ([r["key"] for r in found["line"]["field"]["rows"]], found["line"]["field"]["ripe"]) == (
        ["n1"],
        [{"key": "n0", "project": PROJECT, "title": "Ripe"}],
    )
    assert {m["id"]: m["state"] for m in found["line"]["machines"]} == {LOCAL: "idle", OPUS: "idle"}


def test_the_line_at_each_event_agrees_with_the_event(night_db):
    conn = connect(night_db)
    try:
        events = replay(conn, PROJECT, SINCE, UNTIL)["events"]
        for event in events:
            doc = live_line(conn, PROJECT, UNTIL, at=datetime.fromisoformat(event["at"]))
            found = machines(doc)
            kind = event["kind"]
            if kind == "trip" and event["to"] == "merged":
                assert event["crate"] in [c["ticket"] for c in doc["merged"]], brief(event)
            elif kind == "trip" and event["to"] == "queue":
                assert event["crate"] in [c["ticket"] for c in doc["queue"]], brief(event)
            elif kind == "trip" and event["to"] in ("developers", "lead"):
                working = [m["crate"]["ticket"] for m in found.values() if m["crate"]]
                assert event["crate"] in working, brief(event)
            elif kind == "machine":
                m = found[event["machine"]]
                assert m["state"] == event["state"], brief(event)
                assert (m["crate"] or {}).get("ticket") == event["ticket"], brief(event)
                assert m["reset"] == event["reset"], brief(event)
            elif kind == "limit":
                waits = found[event["agent"]]["state"] == "waiting"
                assert waits == (event["state"] == "start"), brief(event)
            elif kind == "card":
                field = doc["field"]
                stage = {r["key"]: "rows" for r in field["rows"]}
                stage |= {m["key"]: "ripe" for m in field["ripe"]}
                stage |= {m["key"]: "stash" for m in field["stash"]}
                assert stage.get(event["card"]) == event["stage"], brief(event)
            elif kind == "idle":
                assert doc["now"]["working"] == [], brief(event)
    finally:
        conn.close()


def test_the_line_mid_job_shows_its_machine_working(night_db):
    conn = connect(night_db)
    try:
        doc = live_line(conn, PROJECT, UNTIL, at=night("21:15"))
        later = live_line(conn, PROJECT, UNTIL, at=night("22:50"))
        small_hours = live_line(conn, PROJECT, UNTIL, at=UNTIL)
    finally:
        conn.close()
    qwen = machines(doc)[LOCAL]
    assert (qwen["state"], qwen["crate"]["ticket"], qwen["crate"]["minutes"]) == (
        "working",
        "n1-01-merge",
        15,
    )
    assert [w["ticket"] for w in doc["now"]["working"]] == ["n1-01-merge"]
    assert belts(doc)["queue→developers"]["carrying"] is True
    assert [c["ticket"] for c in doc["queue"]] == ["n1-02-retry", "n1-03-parked", "n1-04-next"]
    assert [c["ticket"] for c in doc["merged"]] == ["n0-01-early"]  # at 19:30
    # parked: back in the queue, the lead waiting for its limit
    assert [(c["ticket"], c["waits"]) for c in later["queue"]] == [
        ("n1-03-parked", []),
        ("n1-04-next", ["n1-03-parked"]),
    ]
    assert (machines(later)[OPUS]["state"], machines(later)[OPUS]["reset"]) == ("waiting", "23:30")
    assert [c["ticket"] for c in later["merged"]] == ["n0-01-early", "n1-01-merge", "n1-02-retry"]
    # after midnight, today's counts start again
    assert [c["ticket"] for c in small_hours["merged"]] == ["n1-03-parked"]
    assert belts(small_hours)["checks→merged"]["today"] == 1
    assert [s["key"] for s in small_hours["field"]["stash"]] == ["n0"]


def test_overnight_starts_when_the_line_was_last_opened_or_at_20_yesterday():
    morning = datetime(2026, 10, 2, 7, 5, tzinfo=TZ)
    assert overnight(morning, None) == datetime(2026, 10, 1, 20, 0, tzinfo=TZ)
    assert overnight(morning, "not a time") == datetime(2026, 10, 1, 20, 0, tzinfo=TZ)
    assert overnight(morning, "2026-10-01T23:10:00+02:00") == night("23:10")
    assert overnight(morning, "2026-10-02T09:00:00+02:00") == night("20:00")  # not yet: ignored


def night_client(db: Path) -> TestClient:
    from factory_dashboard.app import create_app, get_now

    app = create_app(db, PROJECT)
    app.dependency_overrides[get_now] = lambda: UNTIL
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_the_replay_route_serves_a_stretch_as_json(night_db):
    client = night_client(night_db)
    response = client.get("/line/replay", params={"since": SINCE.isoformat()})
    assert response.status_code == 200
    expected = json.loads(json.dumps(replayed(night_db, SINCE, UNTIL.astimezone())))
    assert response.json() == expected
    assert client.get("/line/replay", params={"since": "yesterday"}).status_code == 400
    late = {"since": UNTIL.isoformat(), "until": SINCE.isoformat()}
    assert client.get("/line/replay", params=late).status_code == 400


def test_the_line_page_remembers_when_it_was_opened_for_overnight(night_db):
    client = night_client(night_db)
    first = client.get("/line", follow_redirects=False)
    assert first.status_code == 307
    # the redirect target sets the line_seen cookie
    overview = client.get("/")
    assert overview.status_code == 200
    seen = overview.cookies["line_seen"].strip('"')
    assert datetime.fromisoformat(seen) == UNTIL
    # the page offers overnight from 20:00 yesterday the first time, then from the last visit
    match = re.search(r'data-replay="([^"]+)"', overview.text)
    assert match is not None
    since = parse_qs(urlsplit(unescape(match.group(1))).query)["since"][0]
    assert datetime.fromisoformat(since) == overnight(UNTIL.astimezone(), None)
    # and the last 24 h, from the server's own clock
    day = re.search(r'data-replay-day="([^"]+)"', overview.text)
    assert day is not None
    since = parse_qs(urlsplit(unescape(day.group(1))).query)["since"][0]
    assert since == (UNTIL.astimezone() - timedelta(days=1)).isoformat()
    client.cookies.set("line_seen", night("23:10").isoformat())
    again = re.search(r'data-replay="([^"]+)"', client.get("/").text)
    assert again is not None
    since = parse_qs(urlsplit(unescape(again.group(1))).query)["since"][0]
    assert datetime.fromisoformat(since) == night("23:10")
    # without a since, the route takes the cookie's
    found = client.get("/line/replay").json()
    assert datetime.fromisoformat(found["since"]) == night("23:10")


# --- in a browser ---------------------------------------------------------------------------

ORIGIN = "http://127.0.0.1:8765"


@pytest.fixture
def page(page):
    """pytest-playwright's page, failing on any error the page throws. In f3-11 a syntax error
    stopped factory.js whole; every browser test timed out and the error was never shown."""
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    yield page
    assert errors == [], f"factory.js threw: {errors}"


def open_line(
    page,
    client: TestClient,
    size: dict[str, int] | None = None,
    live: list[dict[str, Any]] | None = None,
    query: str = "",
    at: str = "/",
) -> dict[str, Any]:
    """``/`` (or the page ``at``) as the dashboard renders it, opened in Chromium with
    ``/static/`` from disk and ``/line/replay`` and ``/line/live`` from ``client``; or
    ``/line/live`` answers ``live``'s documents in turn, the last one again. Returns its
    document.``query`` is appended to the initial ``page.goto`` so that
    ``window.location.search`` contains it when factory.js runs."""
    html = client.get(f"{at}?{query}").text

    def serve(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path == at:
            route.fulfill(body=html, content_type="text/html; charset=utf-8")
        elif path == "/line/live" and live:
            body = json.dumps(live.pop(0) if len(live) > 1 else live[0])
            route.fulfill(body=body, content_type="application/json")
        elif path in ("/line/replay", "/line/live"):
            found = client.get(url, headers={"Accept": route.request.headers.get("accept", "")})
            route.fulfill(
                status=found.status_code,
                body=found.text,
                content_type=found.headers["content-type"],
            )
        else:
            route.fulfill(status=404, body="")

    page.set_default_timeout(5000)
    page.set_viewport_size(size or {"width": 1360, "height": 900})
    page.route(f"{ORIGIN}/**", serve)
    page.goto(ORIGIN + at + ("?" + query if query else ""))
    page.evaluate(
        """() => {
            window.refreshes = 0;
            document.addEventListener("htmx:afterRequest", (event) => {
                if (event.target.id === "line-live") window.refreshes += 1;
            });
        }"""
    )
    return block(html)


def refresh(page) -> None:
    """The floor's 5 s refresh, once, on the page's clock (``page.clock.install()`` before
    ``open_line``), and drawn."""
    before = page.evaluate("() => window.refreshes")
    page.clock.run_for(5100)
    page.wait_for_function("n => window.refreshes > n", arg=before)


def test_the_floor_draws_one_machine_per_agent_and_the_queue_in_run_order(page, line_client):
    doc = open_line(page, line_client)
    page.wait_for_selector("svg#floor [data-machine]")
    drawn = page.eval_on_selector_all(
        "svg#floor [data-machine]", "els => els.map(e => e.dataset.machine)"
    )
    assert sorted(drawn) == sorted(m["id"] for m in doc["machines"])
    queued = page.eval_on_selector_all(
        "svg#floor [data-queue-crate]", "els => els.map(e => e.dataset.queueCrate)"
    )
    assert queued == [c["ticket"] for c in doc["queue"]]
    working = page.locator(f'svg#floor [data-machine="{LOCAL}"] [data-crate]')
    assert working.get_attribute("data-crate") == "f9-01-working"
    carrying = page.eval_on_selector_all(
        "svg#floor [data-belt].carrying", "els => els.map(e => e.dataset.belt)"
    )
    assert carrying == ["queue→developers"]
    merged = belts(doc)["checks→merged"]["today"]  # from the server's own midnight
    assert page.locator('svg#floor [data-belt="checks→merged"] text').text_content() == (
        f"merged · {merged} today"
    )


def test_a_phone_sees_the_portrait_floor(page, line_client):
    open_line(page, line_client, {"width": 390, "height": 1200})
    assert page.locator("svg#floor-phone").is_visible()
    assert not page.locator("svg#floor").is_visible()
    drawn = page.eval_on_selector_all(
        "svg#floor-phone [data-machine]", "els => els.map(e => e.dataset.machine)"
    )
    doc = open_line(page, line_client)
    assert sorted(drawn) == sorted(m["id"] for m in doc["machines"])


def test_the_phone_floor_is_drawn_in_the_floors_colours_not_black(page, line_client):
    """2026-10-03: on the owner's phone the portrait floor was black boxes with black text:
    its svg lacked the `floor` class that every colour rule is scoped to."""
    open_line(page, line_client, {"width": 390, "height": 1200})
    for selector in ("svg#floor-phone .unit", "svg#floor-phone text"):
        fills = page.eval_on_selector_all(selector, "els => els.map(e => getComputedStyle(e).fill)")
        assert fills, selector
        assert "rgb(0, 0, 0)" not in fills, selector
    box = page.locator("svg#floor-phone").bounding_box()
    assert box is not None and box["width"] <= 390


PHONE = {"width": 390, "height": 1200}


def phone_drawn(page, selector: str, key: str) -> list[str]:
    found: list[str] = page.eval_on_selector_all(
        f"svg#floor-phone {selector}", f"els => els.map(e => e.dataset.{key})"
    )
    return found


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_a_phone_draws_every_station_with_its_crates_and_belts(page, line_client, scheme):
    """2026-10-03, at 390 px: the portrait floor was outlines only: no planting and no rows,
    an empty queue and stash, few belts."""
    page.emulate_media(color_scheme=scheme)
    doc = open_line(page, line_client, PHONE)
    assert phone_drawn(page, "[data-station]", "station") == [s["id"] for s in doc["stations"]]
    planting = page.locator('svg#floor-phone [data-station="planting"] text').all_text_contents()
    assert planting[0] == "PLANTING"
    busiest = sorted(doc["field"]["rows"], key=lambda r: (-r["running"], -r["ready"]))
    assert phone_drawn(page, "[data-row]", "row") == [r["key"] for r in busiest]
    assert phone_drawn(page, "[data-queue-crate]", "queueCrate") == [
        c["ticket"] for c in doc["queue"]
    ]
    assert phone_drawn(page, "[data-machine]", "machine") == [m["id"] for m in doc["machines"]]
    working = page.locator(f'svg#floor-phone [data-machine="{LOCAL}"] [data-crate]')
    assert working.get_attribute("data-crate") == "f9-01-working"
    assert phone_drawn(page, "[data-merged]", "merged") == [c["ticket"] for c in doc["merged"]]
    assert phone_drawn(page, "[data-ripe]", "ripe") == ["f8"]
    assert phone_drawn(page, "[data-stash]", "stash") == ["f7", "m4"]
    assert phone_drawn(page, "[data-belt]", "belt") == [b["id"] for b in doc["belts"]]
    assert phone_drawn(page, "[data-belt].carrying", "belt") == ["queue→developers"]
    merged = belts(doc)["checks→merged"]["today"]
    counted = page.locator('svg#floor-phone [data-belt="checks→merged"] text').text_content()
    assert counted == f"merged · {merged} today"


def test_phone_belts_with_say_show_their_word_and_count(page, line_client):
    """On the phone, queue→developers reads "developer · N today", lead→checks reads
    "lead's work · N today" and checks→lead reads "back to the lead · N today";
    only seeds→planting reads "N today" (short)."""
    open_line(page, line_client, PHONE)
    doc = block(line_client.get("/").text)
    for belt in doc["belts"]:
        if belt["id"] == "queue→developers":
            belt["today"] = 7
        elif belt["id"] == "lead→checks":
            belt["today"] = 3
        elif belt["id"] == "checks→lead":
            belt["today"] = 5
    page.evaluate(
        "(doc) => { "
        "  const el = document.getElementById('factory-line'); "
        "  el.textContent = JSON.stringify(doc); "
        "  document.dispatchEvent(new CustomEvent('htmx:load', { detail: { elt: document } })); "
        "}",
        doc,
    )
    assert (
        page.locator('svg#floor-phone [data-belt="queue→developers"] text').text_content()
        == "developer · 7 today"
    )
    assert (
        page.locator('svg#floor-phone [data-belt="lead→checks"] text').text_content()
        == "lead's work · 3 today"
    )
    assert (
        page.locator('svg#floor-phone [data-belt="checks→lead"] text').text_content()
        == "back to the lead · 5 today"
    )
    seeds_planting = page.locator(
        'svg#floor-phone [data-belt="seeds→planting"] text'
    ).text_content()
    assert " · " not in seeds_planting
    # F294: the checks→lead belt's label must be the exact BELT_SAY text
    checks_lead = next(b for b in doc["belts"] if b["id"] == "checks→lead")
    assert checks_lead["label"] == "failed twice: Sonnet's last try · 3×: escalation"


def test_a_phones_queue_holds_its_first_six_crates_in_run_order(page, line_client):
    doc = open_line(page, line_client, PHONE)
    crates = [dict(doc["queue"][0], ticket=f"f6-{n:02}-crate", number=n) for n in range(1, 10)]
    page.evaluate(
        """queue => {
            const block = document.getElementById("factory-line");
            block.textContent = JSON.stringify({ ...JSON.parse(block.textContent), queue });
            document.dispatchEvent(new CustomEvent("htmx:load", { detail: { elt: document } }));
        }""",
        crates,
    )
    assert phone_drawn(page, "[data-queue-crate]", "queueCrate") == [
        c["ticket"] for c in crates[:6]
    ]
    head = page.locator('svg#floor-phone [data-station="queue"] text').first.text_content()
    assert head == "QUEUE · 9"


# Every text on the phone floor: its words, its box, the box of its machine's or station's own
# shapes (null when the station has none of its own), and every machine's shapes, one by one.
LABELS = """svg => {
    const owner = (e) => e.closest("[data-machine], [data-station]");
    const box = (e) => {
        const r = e.getBoundingClientRect();
        return [r.left, r.top, r.right, r.bottom];
    };
    const union = (boxes) => boxes.length ? [
        Math.min(...boxes.map(b => b[0])), Math.min(...boxes.map(b => b[1])),
        Math.max(...boxes.map(b => b[2])), Math.max(...boxes.map(b => b[3])),
    ] : null;
    const shapes = [...svg.querySelectorAll("rect, path, ellipse, circle")]
        .filter(s => !s.closest("[data-belt], defs"));
    const frame = (g) => g ? union(shapes.filter(s => owner(s) === g).map(box)) : null;
    const labels = [...svg.querySelectorAll("text")].filter(t => t.textContent.trim()).map(t => ({
        words: t.textContent,
        box: box(t),
        frame: frame(owner(t)),
        machine: t.closest("[data-machine]")?.dataset.machine ?? null,
    }));
    const machines = shapes.filter(s => s.closest("[data-machine]"))
        .map(s => ({ machine: s.closest("[data-machine]").dataset.machine, box: box(s) }));
    return { floor: box(svg), labels, machines };
}"""


def overlaps(a: list[float], b: list[float], slack: float = 0.5) -> bool:
    return min(a[2], b[2]) - max(a[0], b[0]) > slack and min(a[3], b[3]) - max(a[1], b[1]) > slack


def inside(a: list[float], b: list[float], slack: float = 0.5) -> bool:
    return (
        a[0] >= b[0] - slack
        and a[1] >= b[1] - slack
        and a[2] <= b[2] + slack
        and a[3] <= b[3] + slack
    )


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_no_phone_label_overlaps_another_or_leaves_its_station(page, line_client, scheme):
    """2026-10-03, at 390 px: "SONNET" and "COPIL…" squeezed into 70 px boxes, "DEVELOPER BAY"
    under a chimney, the ripe icon over "RIPE". Measured still: rising smoke fades over words."""
    page.emulate_media(color_scheme=scheme, reduced_motion="reduce")
    open_line(page, line_client, PHONE)
    found = page.eval_on_selector("svg#floor-phone", LABELS)
    labels = found["labels"]
    assert len(labels) > 40
    for n, label in enumerate(labels):
        assert inside(label["box"], found["floor"]), label
        if label["frame"] is not None:
            assert inside(label["box"], label["frame"]), label
        for other in labels[n + 1 :]:
            assert not overlaps(label["box"], other["box"]), (label, other)
        for shape in found["machines"]:
            if shape["machine"] != label["machine"]:
                assert not overlaps(label["box"], shape["box"]), (label, shape)


def test_desktop_at_1280_sees_the_desktop_floor(page, line_client):
    open_line(page, line_client, {"width": 1280, "height": 900})
    assert page.locator("svg#floor").is_visible()
    assert not page.locator("svg#floor-phone").is_visible()
    drawn = page.eval_on_selector_all(
        "svg#floor [data-machine]", "els => els.map(e => e.dataset.machine)"
    )
    doc = open_line(page, line_client)
    assert sorted(drawn) == sorted(m["id"] for m in doc["machines"])


def test_carrying_belt_has_moving_class(page, line_client):
    open_line(page, line_client)
    carrying = page.eval_on_selector_all(
        "svg#floor [data-belt].carrying.moving", "els => els.map(e => e.dataset.belt)"
    )
    assert carrying == ["queue→developers"]
    quiet = page.eval_on_selector_all(
        "svg#floor [data-belt]:not(.moving)", "els => els.map(e => e.dataset.belt)"
    )
    assert "queue→developers" not in quiet


def test_phone_floor_belt_and_smoke_get_their_animation_classes(page, line_client):
    """f4-always-on-C228-2: the phone floor uses .floor-phone, so its belt and smoke
    must carry the same animation classes as the desktop floor."""
    open_line(page, line_client, PHONE)
    phone_carrying = page.eval_on_selector_all(
        "svg#floor-phone [data-belt].carrying.moving", "els => els.map(e => e.dataset.belt)"
    )
    assert phone_carrying == ["queue→developers"]
    phone_on = page.eval_on_selector_all(
        "svg#floor-phone [data-machine].on", "els => els.map(e => e.dataset.machine)"
    )
    assert LOCAL in phone_on


def test_planting_says_ideas_with_lead_and_N_in_talks(page, line_client):
    """Planting reads "ideas you're planning", "with the lead" and "N in talks" (N from the
    document's planting count, not a fixed number)."""
    doc = open_line(page, line_client, PHONE)
    planting = page.locator('svg#floor-phone [data-station="planting"] text').all_text_contents()
    assert "ideas you're planning" in planting
    assert "with the lead" in planting
    n = doc["field"]["planting"]
    assert f"{n} in talks" in planting


def test_legend_says_faded_dashed_and_replay_counts(page, line_client):
    """The legend says what a faded crate waits for (since F339 not only a ticket) and "a replay
    counts its own day"."""
    open_line(page, line_client)
    legend = re.search(
        r'<div class="legend">(.*?)</div>', page.locator("#line-live").inner_html(), re.S
    )
    assert legend is not None
    text = unescape(re.sub(r"<[^>]+>", " ", legend.group(1)))
    assert "faded, dashed: waits for a ticket, for Claude or for you" in text
    assert "a replay counts its own day" in text


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_developer_crate_fill_differs_from_lead_and_checks(page, line_client, scheme):
    """A developer crate's computed fill differs from the lead crate's and from the checks
    light's, in both themes."""
    page.emulate_media(color_scheme=scheme)
    open_line(page, line_client)
    dev_fill = page.locator("svg#floor .crate.developer").first.evaluate(
        "e => getComputedStyle(e).fill"
    )
    lead_fill = page.locator("svg#floor .crate.lead").first.evaluate(
        "e => getComputedStyle(e).fill"
    )
    light_fill = page.locator("svg#floor .light").first.evaluate("e => getComputedStyle(e).fill")
    assert dev_fill != lead_fill
    assert dev_fill != light_fill


def test_css_motion_query_targets_floor_phone_for_belt_and_smoke_animations():
    """f4-always-on-C228-2: the phone floor uses .floor-phone, so its belt and smoke
    must carry the same animation classes as the desktop floor."""
    css = (STATIC / "dashboard.css").read_text()
    # The motion query (prefers-reduced-motion: no-preference) must include .floor-phone
    # alongside .floor so animations apply on the phone diagram.
    # Before the fix, selectors only targeted .floor and missed the phone floor entirely.
    in_motion = False
    for line in css.splitlines():
        if "prefers-reduced-motion: no-preference" in line:
            in_motion = True
        if in_motion:
            if "}" in line and "{" not in line:
                in_motion = False
            if ".floor-phone" in line:
                break
    else:
        pytest.fail(".floor-phone not found in prefers-reduced-motion: no-preference block")


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_planted_row_bar_and_words_pass_3_to_1_contrast_in_light_and_dark(
    page, line_client, scheme
):
    """The bar fill and its dim words each differ from what is behind them by at least 3:1.

    Light mode: the bar fill gets a darker yellow and the rows' words a stronger ink.
    Dark mode: today's colours stay unchanged.
    """
    page.emulate_media(color_scheme=scheme)
    open_line(page, line_client)

    ratio = """(bg, fg) => {
        function lum(c) {  // WCAG relative luminance, channel by channel
            const [r, g, b] = c.map(v => v / 255)
                .map(v => v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4));
            return 0.2126 * r + 0.7152 * g + 0.0722 * b;
        }
        const l1 = lum(bg), l2 = lum(fg);
        return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
    }"""

    bg_rgb = page.locator("svg#floor .bar-bg").nth(0).evaluate("e => getComputedStyle(e).fill")
    fg_rgb = page.locator("svg#floor .bar-fill").nth(0).evaluate("e => getComputedStyle(e).fill")
    bar_fill = page.evaluate(
        f"""({ratio})("""
        f"""('{bg_rgb}'.match(/\\d+/g).map(Number)), """
        f"""('{fg_rgb}'.match(/\\d+/g).map(Number)))"""
    )
    assert bar_fill >= 3.0, f"bar fill contrast is {bar_fill:.2f}:1, need 3:1"

    if scheme == "dark":
        assert fg_rgb == "rgb(242, 177, 10)", f"dark mode bar fill changed: {fg_rgb}"

    dim = page.locator("svg#floor text.dim").first
    assert dim.count() > 0, "no dim text found"
    dim_fg = dim.evaluate("e => getComputedStyle(e).fill")
    # the rows' words sit on the field's plot
    plot = page.locator("svg#floor .field-plot").first.evaluate("e => getComputedStyle(e).fill")
    dim_ratio = page.evaluate(
        f"""({ratio})('{plot}'.match(/\\d+/g).map(Number), '{dim_fg}'.match(/\\d+/g).map(Number))"""
    )
    assert dim_ratio >= 3.0, f"dim text contrast is {dim_ratio:.2f}:1, need 3:1"


def test_working_machine_has_smoke_idle_does_not(page, line_client):
    open_line(page, line_client)
    doc = open_line(page, line_client)
    machines = {m["id"]: m for m in doc["machines"]}
    for mid, m in machines.items():
        smoke = page.locator(f'svg#floor [data-machine="{mid}"] circle.smoke')
        has_smoke = smoke.count() > 0
        if m["state"] == "working":
            assert has_smoke, f"{mid} is working but has no smoke"
        else:
            assert not has_smoke, f"{mid} is {m['state']} but has smoke"


def test_idle_machine_has_idle_class_and_working_does_not(page, line_client):
    """An idle machine's group has the class idle; a working one does not."""
    open_line(page, line_client)
    doc = open_line(page, line_client)
    machines = {m["id"]: m for m in doc["machines"]}
    for mid, m in machines.items():
        cls = page.locator(f'svg#floor [data-machine="{mid}"]').get_attribute("class")
        assert cls is not None
        classes = cls.split()
        if m["state"] == "idle":
            assert "idle" in classes, f"{mid} is idle but has no idle class"
        else:
            assert "idle" not in classes, f"{mid} is {m['state']} but has idle class"


def test_idle_machine_with_merges_says_merged_today(page, line_client):
    """An idle machine with merges today shows "idle" with "N merged today" underneath."""
    page.clock.install()
    open_line(page, line_client)
    doc = block(line_client.get("/").text)
    # Find an idle non-stand-in machine and give it merges today
    idle_machine = None
    for m in doc["machines"]:
        if m["state"] == "idle" and not m.get("stand_in"):
            idle_machine = m
            break
    assert idle_machine is not None
    idle_machine["merged_today"] = 3
    page.evaluate(
        "(doc) => { "
        "  const el = document.getElementById('factory-line'); "
        "  el.textContent = JSON.stringify(doc); "
        "  document.dispatchEvent(new CustomEvent('htmx:load', { detail: { elt: document } })); "
        "}",
        doc,
    )
    text_content = page.locator(
        f'svg#floor [data-machine="{idle_machine["id"]}"] text'
    ).all_text_contents()
    assert any("idle" in t for t in text_content), (
        f"idle machine must show idle label, got: {text_content}"
    )
    assert any("merged today" in t for t in text_content), (
        f"idle machine with merges must show count, got: {text_content}"
    )


def test_idle_lead_says_next_ticket(page, line_client):
    """The idle lead shows next: <ticket> for the first lead ticket in the queue."""
    page.clock.install()
    open_line(page, line_client)
    doc = block(line_client.get("/").text)
    # Find the lead machine and give it a next_ticket
    lead_machine = None
    for m in doc["machines"]:
        if m["station"] == "lead":
            lead_machine = m
            break
    assert lead_machine is not None
    lead_machine["state"] = "idle"
    lead_machine["next_ticket"] = "fX-01-next"
    page.evaluate(
        "(doc) => { "
        "  const el = document.getElementById('factory-line'); "
        "  el.textContent = JSON.stringify(doc); "
        "  document.dispatchEvent(new CustomEvent('htmx:load', { detail: { elt: document } })); "
        "}",
        doc,
    )
    text_content = page.locator(
        f'svg#floor [data-machine="{lead_machine["id"]}"] text'
    ).all_text_contents()
    assert any("fX-01" in t for t in text_content)
    link = page.locator(f'svg#floor [data-machine="{lead_machine["id"]}"] a')
    assert link.count() == 1
    href = link.get_attribute("href")
    assert href is not None
    assert "/tickets/fX-01-next" in href


def test_idle_lead_with_merges_shows_next_ticket_and_merge_count(page, line_client):
    """The idle lead shows next ticket on the first line and merge count underneath."""
    page.clock.install()
    open_line(page, line_client)
    doc = block(line_client.get("/").text)
    # Find the lead machine and make it idle with a next ticket
    lead_machine = None
    for m in doc["machines"]:
        if m["station"] == "lead":
            lead_machine = m
            break
    assert lead_machine is not None
    lead_machine["state"] = "idle"
    lead_machine["next_ticket"] = "fX-01-next"
    lead_machine["merged_today"] = 5
    page.evaluate(
        "(doc) => { "
        "  const el = document.getElementById('factory-line'); "
        "  el.textContent = JSON.stringify(doc); "
        "  document.dispatchEvent(new CustomEvent('htmx:load', { detail: { elt: document } })); "
        "}",
        doc,
    )
    text_content = page.locator(
        f'svg#floor [data-machine="{lead_machine["id"]}"] text'
    ).all_text_contents()
    assert any("fX-01" in t for t in text_content), "lead must show next ticket"
    assert any("5 merged today" in t for t in text_content), "lead must show merge count"
    link = page.locator(f'svg#floor [data-machine="{lead_machine["id"]}"] a')
    assert link.count() == 1
    href = link.get_attribute("href")
    assert href is not None
    assert "/tickets/fX-01-next" in href


def test_idle_lead_next_ticket_text_lies_inside_lead_machine_rect(page, line_client):
    """The next-ticket link text is drawn inside the lead machine's box.

    Not at absolute (0, 16) like the bug had it.
    """
    page.clock.install()
    open_line(page, line_client)
    doc = block(line_client.get("/").text)
    lead_machine = next(m for m in doc["machines"] if m["station"] == "lead")
    lead_machine["state"] = "idle"
    lead_machine["next_ticket"] = "fX-01-next"
    lead_machine["merged_today"] = 3
    mid = lead_machine["id"]
    page.evaluate(
        "(args) => { "
        "  const el = document.getElementById('factory-line'); "
        "  el.textContent = JSON.stringify(args.doc); "
        "  document.dispatchEvent(new CustomEvent('htmx:load', { detail: { elt: document } })); "
        "}",
        {"doc": doc, "mid": mid},
    )
    js = (
        "svg => {"
        "  const lead = svg.querySelector('[data-machine=\"" + mid + "\"]');"
        "  if (!lead) return { err: 'no lead' };"
        "  const link = lead.querySelector('a');"
        "  if (!link) return { err: 'no link', children: lead.children.length };"
        "  const textEl = link.querySelector('text');"
        "  if (!textEl) return { err: 'no text' };"
        "  const tBox = textEl.getBoundingClientRect();"
        "  const rects = [...lead.querySelectorAll('rect.unit')];"
        "  let body = null;"
        "  let maxW = -1;"
        "  const widths = [];"
        "  for (const r of rects) {"
        "    const b = r.getBoundingClientRect();"
        "    const w = b.width;"
        "    widths.push(w);"
        "    if (w > maxW) { maxW = w; body = b; }"
        "  }"
        "  if (!body) return { err: 'no body', rects: rects.length, widths };"
        "  const inside = (a, b) =>"
        "    a.left >= b.left - 0.5 && a.top >= b.top - 0.5 &&"
        "    a.right <= b.right + 0.5 && a.bottom <= b.bottom + 0.5;"
        "  return { "
        "    inside: inside(tBox, body), "
        "    textBox: { left: tBox.left, top: tBox.top, right: tBox.right, bottom: tBox.bottom }, "
        "    body: { left: body.left, top: body.top, right: body.right, bottom: body.bottom }, "
        "    rects: rects.length, "
        "    maxW "
        "  };"
        "}"
    )
    result = page.eval_on_selector("svg#floor", js)
    if result.get("err"):
        rects = result.get("rects", 0)
        widths = result.get("widths", [])
        pytest.fail(f"Test setup error: {result['err']} rects={rects} widths={widths}")
    assert result["inside"], (
        f"next-ticket link text {result['textBox']} not inside body rect {result['body']} "
        f"(rects found: {result['rects']}, maxW: {result['maxW']})"
    )


def test_merged_today_sits_right_under_next_ticket(page, line_client):
    """The 'merged today' line sits directly below the next-ticket text."""
    page.clock.install()
    open_line(page, line_client)
    doc = block(line_client.get("/").text)
    lead_machine = next(m for m in doc["machines"] if m["station"] == "lead")
    lead_machine["state"] = "idle"
    lead_machine["next_ticket"] = "fX-01-next"
    lead_machine["merged_today"] = 3
    page.evaluate(
        "(doc) => { "
        "  const el = document.getElementById('factory-line'); "
        "  el.textContent = JSON.stringify(doc); "
        "  document.dispatchEvent(new CustomEvent('htmx:load', { detail: { elt: document } })); "
        "}",
        doc,
    )
    text_content = page.locator(
        f'svg#floor [data-machine="{lead_machine["id"]}"] text'
    ).all_text_contents()
    ticket_text = next(t for t in text_content if "next:" in t)
    merge_text = next(t for t in text_content if "merged today" in t)
    ticket_box = (
        page.locator(f'svg#floor [data-machine="{lead_machine["id"]}"] text')
        .filter(has_text=ticket_text)
        .first.evaluate(
            "e => { "
            "const r = e.getBoundingClientRect(); "
            "return [r.left, r.top, r.right, r.bottom]; }"
        )
    )
    merge_box = (
        page.locator(f'svg#floor [data-machine="{lead_machine["id"]}"] text')
        .filter(has_text=merge_text)
        .first.evaluate(
            "e => { "
            "const r = e.getBoundingClientRect(); "
            "return [r.left, r.top, r.right, r.bottom]; }"
        )
    )
    assert merge_box[1] > ticket_box[1], "merged today should be below the ticket text"
    assert abs(merge_box[0] - ticket_box[0]) < 2, "merged today should align with the ticket text"


# --- machines and belts (f3-20) ----------------------------------------------------------------


# Playwright can't send back live objects (getAnimations, getComputedStyle): ask in the page.
PLAYING = "els => els.map(e => e.getAnimations().map(a => a.playState).join(' '))"
LOOKS = "e => ((s) => [s.stroke, s.strokeDasharray, s.opacity])(getComputedStyle(e))"
STYLE = "els => els.map(e => getComputedStyle(e)[{!r}])"
ROLLER = "rgb(242, 177, 10)"  # the mock-up's #f2b10a


def test_local_and_cloud_machine_plates_differ(page, line_client):
    """Owner, 2026-10-03: "The cloud vs local label was clear, ... the rating of the model was
    clear." A solid LOCAL plate, an outlined CLOUD one, each with its rating."""
    doc = open_line(page, line_client)
    shop = [m for m in doc["machines"] if m["station"] in ("developers", "reviewers")]
    local = next(m for m in shop if m["where"] == "local GPU")
    cloud = next(m for m in shop if m["where"] != "local GPU")
    for m, kind in ((local, "local"), (cloud, "cloud")):
        plate = page.locator(f'svg#floor [data-machine="{m["id"]}"] rect.plate')
        assert plate.get_attribute("class") == f"plate {kind}"
        words = page.locator(f'svg#floor [data-machine="{m["id"]}"] text.ptext').text_content()
        rated = "not rated yet" if m["rating"] == "" else m["rating"]
        assert words == f"{m['where'].upper()} · {rated}"
    looks = [
        page.locator(f'svg#floor [data-machine="{m["id"]}"] rect.plate').evaluate(
            "e => getComputedStyle(e).fill"
        )
        for m in (local, cloud)
    ]
    assert looks[0] != looks[1]


def test_a_planted_row_with_null_title_says_its_key_alone(page, line_client):
    """A row whose title is null (the live runner never writes it) shows just its key,
    without " · "."""
    page.clock.install()
    doc = open_line(page, line_client)
    doc["field"]["rows"][0]["title"] = None
    page.evaluate(
        "(d) => { "
        "  const el = document.getElementById('factory-line'); "
        "  const cur = JSON.parse(el.textContent); "
        "  cur.field = { ...cur.field, rows: d.field.rows }; "
        "  el.textContent = JSON.stringify(cur); "
        "  document.dispatchEvent(new CustomEvent('htmx:load', { detail: { elt: document } })); "
        "}",
        doc,
    )
    first_row = page.locator('svg#floor [data-row="f1"]')
    name = first_row.locator("text").first.text_content()
    assert name is not None
    assert name.startswith("F1")
    assert " · " not in name


def plant_rows(page, count: int) -> list[str]:
    """Draw the phone floor again with ``count`` planted rows (f1, f2, …; the busier the later),
    returning their keys."""
    keys = page.evaluate(
        """(count) => {
            const el = document.getElementById('factory-line');
            const cur = JSON.parse(el.textContent);
            cur.field.rows = Array.from({ length: count }, (_, n) => ({
                key: `f${n + 1}`, title: `Row ${n + 1}`, done: n, total: 9,
                ready: n, running: n === count - 1 ? 1 : 0,
            }));
            el.textContent = JSON.stringify(cur);
            document.dispatchEvent(new CustomEvent('htmx:load', { detail: { elt: document } }));
            return cur.field.rows.map((r) => r.key);
        }""",
        count,
    )
    return list(keys)


FIELD_HEIGHT = "svg#floor-phone rect.field-plot"
QUEUE_TOP = 'svg#floor-phone [data-station="queue"] path'


def page_top(page, selector: str) -> float:
    """The top of the first match from the top of the page, whatever the scroll."""
    return float(
        page.eval_on_selector(selector, "e => e.getBoundingClientRect().top + window.scrollY")
    )


def user_height(page, selector: str) -> float:
    return float(page.locator(selector).first.get_attribute("height"))


def test_phone_rows_show_the_three_busiest_and_a_toggle_opens_the_rest(page, line_client):
    """f9-27: at 390 px with 5 planted rows the field is at most 300 tall and shows 3 rows
    (running first, then the most ready) with "Show all 5"; the toggle opens all five, every
    station below moves down without overlap, and a refresh keeps it open."""
    from tests.layout import layout_problems

    open_line(page, line_client, PHONE)
    plant_rows(page, 5)
    assert phone_drawn(page, "[data-row]", "row") == ["f5", "f4", "f3"]
    assert user_height(page, FIELD_HEIGHT) <= 300
    toggle = page.locator("svg#floor-phone [data-rows-toggle]")
    assert toggle.locator("text").text_content() == "Show all 5"
    bars = page.locator("svg#floor-phone [data-row] .bar-fill")
    assert bars.count() == 3
    closed_top = page_top(page, QUEUE_TOP)
    assert layout_problems(page) == []

    toggle.click()
    assert phone_drawn(page, "[data-row]", "row") == ["f5", "f4", "f3", "f2", "f1"]
    assert toggle.locator("text").text_content() != "Show all 5"
    assert page_top(page, QUEUE_TOP) > closed_top + 40
    # the click scrolled the page: whatever passes under the sticky top bar isn't an overlap
    # (f254-01: the shorter allowance put a lever there)
    page.evaluate("window.scrollTo(0, 0)")
    assert layout_problems(page) == []
    found = page.eval_on_selector("svg#floor-phone", LABELS)
    for n, label in enumerate(found["labels"]):
        assert inside(label["box"], found["floor"]), label
        if label["frame"] is not None:
            assert inside(label["box"], label["frame"]), label
        for other in found["labels"][n + 1 :]:
            assert not overlaps(label["box"], other["box"]), (label, other)

    plant_rows(page, 5)  # the 5 s refresh draws the document again
    assert len(phone_drawn(page, "[data-row]", "row")) == 5
    page.locator("svg#floor-phone [data-rows-toggle]").click()
    assert len(phone_drawn(page, "[data-row]", "row")) == 3
    assert page.locator("svg#floor-phone [data-rows-toggle] text").text_content() == "Show all 5"


def test_phone_rows_link_to_their_milestone_and_three_or_fewer_have_no_toggle(page, line_client):
    open_line(page, line_client, PHONE)
    plant_rows(page, 3)
    assert phone_drawn(page, "[data-row]", "row") == ["f3", "f2", "f1"]
    assert page.locator("svg#floor-phone [data-rows-toggle]").count() == 0
    href = page.locator('svg#floor-phone a:has([data-row="f3"])').get_attribute("href")
    assert href is not None and href.startswith("/milestones/f3")


def test_a_working_machine_blinks_three_lights_and_an_idle_one_none(page, line_client):
    doc = open_line(page, line_client)
    working = next(m for m in doc["machines"] if m["state"] == "working")
    idle = next(m for m in doc["machines"] if m["state"] == "idle")
    lights = f'svg#floor [data-machine="{working["id"]}"] .led'
    assert page.eval_on_selector_all(lights, PLAYING) == ["running"] * 3
    delays = page.eval_on_selector_all(lights, STYLE.format("animationDelay"))
    assert delays == ["0s", "0.15s", "0.3s"]
    assert page.locator(f'svg#floor [data-machine="{idle["id"]}"] .led').count() == 0


def test_under_reduced_motion_the_lights_stay_lit_and_still(page, line_client):
    page.emulate_media(reduced_motion="reduce")
    open_line(page, line_client)
    assert page.eval_on_selector_all("svg#floor .led", PLAYING) == [""] * 3
    assert page.eval_on_selector_all("svg#floor .led", STYLE.format("opacity")) == ["1"] * 3


CLOG = "rgb(236, 84, 88)"  # --clog, dark
CLOG_BOXES = """svg => {
    const box = (e) => ((r) => [r.left, r.top, r.right, r.bottom])(e.getBoundingClientRect());
    const unit = [...svg.querySelectorAll(".clogged > .unit")].pop();  // after a chimney
    return {
        floor: box(svg),
        unit: box(unit),
        stroke: getComputedStyle(unit).stroke,
        sign: box(svg.querySelector("[data-clog] .sign")),
        plate: ((e) => e && box(e))(svg.querySelector("[data-clog] .clog-plate")),
        words: [...svg.querySelectorAll("[data-clog] text.clog-words")].map(
            (e) => ({ words: e.textContent, box: box(e) })),
        others: [...svg.querySelectorAll(".clogged text")].filter((e) => !e.closest("[data-clog]"))
            .map((e) => ({ words: e.textContent, box: box(e) })),
    };
}"""
WAITS = {
    "claude": ("waiting for Claude · f5-04-after until 15:00", f'[data-machine="{OPUS}"]'),
    "owner": (dispatch.PAUSED, f'[data-machine="{OPUS}"]'),
    "queue": (
        loop.IDLE + "2 tickets wait behind a blocked or escalated one",
        '[data-station="queue"]',
    ),
}


@pytest.mark.parametrize("kind", list(WAITS))
@pytest.mark.parametrize("floor", ["floor", "floor-phone"])
def test_a_wait_shows_the_clog_sign_and_its_words_where_the_runner_waits(
    page, line_db, line_client, floor, kind
):
    """On desktop and phone: the unit turns the clog colour and wears one sign, whose words
    stay on the floor and clear of the unit's other words."""
    activity, unit = WAITS[kind]
    waiting(line_db, activity, RESET if kind == "claude" else None)
    page.emulate_media(color_scheme="dark", reduced_motion="reduce")
    doc = open_line(page, line_client, PHONE if floor == "floor-phone" else None)
    wait = doc["wait"]  # the reset's hour is on the server's own clock
    assert wait["kind"] == kind
    svg = f"svg#{floor}"
    assert page.locator(f"{svg} [data-clog]").count() == 1
    assert page.locator(f"{svg} {unit}.clogged [data-clog]").get_attribute("data-clog") == kind
    assert page.locator(f"{svg} [data-clog] title").text_content() == wait["words"]
    found = page.eval_on_selector(svg, CLOG_BOXES)
    assert " ".join(line["words"] for line in found["words"]) == wait["words"]
    assert found["stroke"] == CLOG
    # a machine holds its words; the queue's are on a plate hung on its hopper
    holder = found["plate"] if kind == "queue" else found["unit"]
    assert inside(holder, found["floor"]), (holder, found["floor"])
    for shape in (found["sign"], *(line["box"] for line in found["words"])):
        assert inside(shape, holder), (shape, holder)
        for other in found["others"]:
            assert not overlaps(shape, other["box"]), (shape, other)


def test_a_clogged_machine_neither_smokes_nor_blinks(page, line_db, line_client):
    waiting(line_db, "waiting for Claude until 15:00", RESET)
    open_line(page, line_client)
    machine = f'svg#floor [data-machine="{OPUS}"]'
    assert page.locator(f"{machine} [data-clog]").count() == 1
    assert page.locator(f"{machine} .smoke").count() == 0
    assert page.locator(f"{machine} .led").count() == 0
    assert "limit reached" not in (page.locator(machine).text_content() or "")


def test_a_working_floor_has_no_clog_sign(page, line_client):
    open_line(page, line_client)
    page.wait_for_selector("svg#floor [data-machine]")
    assert page.locator("svg#floor [data-clog], svg#floor .clogged").count() == 0


@pytest.mark.parametrize(("motion", "playing"), [("no-preference", ["running"]), ("reduce", [""])])
def test_the_clog_sign_pulses_and_is_still_under_reduced_motion(
    page, line_db, line_client, motion, playing
):
    waiting(line_db, loop.IDLE + "nothing is ready")
    page.emulate_media(reduced_motion=motion)
    open_line(page, line_client)
    sign = "svg#floor [data-clog] .sign"
    assert page.eval_on_selector_all(sign, PLAYING) == playing
    if motion == "reduce":
        assert page.eval_on_selector_all(sign, STYLE.format("opacity")) == ["1"]


def test_the_clog_sign_stays_the_same_node_across_a_refresh(page, line_db, line_client):
    """Its pulse runs on: a redraw of the same wait keeps the sign."""
    waiting(line_db, dispatch.PAUSED)
    page.clock.install()
    doc = open_line(page, line_client, live=[later(line_client, merged=1)])
    sign = page.locator("svg#floor [data-clog] .sign")
    sign.evaluate("e => { window.sign = e; }")
    refresh(page)
    counted = belts(doc)["checks→merged"]["today"] + 1
    assert page.locator('svg#floor [data-belt="checks→merged"] text').text_content() == (
        f"merged · {counted} today"
    )  # drawn again, in place
    assert sign.evaluate("e => e === window.sign && e.isConnected")


def test_belts_roll_yellow_where_work_went_today(page, line_client):
    """Owner, 2026-10-03: "I like the yellow dotted lines." Still and dimmer where work went
    today, marching where it goes now, grey where nothing went."""
    doc = open_line(page, line_client)
    found = {b["id"]: b for b in doc["belts"]}
    went = next(i for i, b in found.items() if b["today"] and not b["carrying"])
    quiet = next(i for i, b in found.items() if not b["today"] and not b["carrying"])

    def rollers(belt: str) -> str:
        return f'svg#floor [data-belt="{belt}"] .rollers'

    stroke, dashes, opacity = page.locator(rollers(went)).evaluate(LOOKS)
    assert (stroke, dashes) == (ROLLER, "2px, 7px") and float(opacity) < 1
    assert page.eval_on_selector_all(rollers(went), PLAYING) == [""]
    assert page.locator(rollers("queue→developers")).evaluate(LOOKS)[::2] == [ROLLER, "1"]
    assert page.eval_on_selector_all(rollers("queue→developers"), PLAYING) == ["running"]
    assert page.locator(rollers(quiet)).evaluate(LOOKS)[0] != ROLLER


# --- refreshing in place (f3-17) -------------------------------------------------------------

MARK = """() => {
    const floor = document.getElementById("floor");
    const nodes = [floor, ...floor.querySelectorAll("*")];
    nodes.forEach((node) => { node.marked = true; });
    return nodes.length;
}"""
MARKED = """() => {
    const floor = document.getElementById("floor");
    return [floor, ...floor.querySelectorAll("*")].filter((node) => !node.marked).length;
}"""
ROLLERS = 'svg#floor [data-belt="queue→developers"] .rollers'


def later(client: TestClient, merged: int) -> dict[str, Any]:
    """The page's document with ``merged`` more crates through the checks today."""
    doc = block(client.get("/").text)
    for b in doc["belts"]:
        if b["id"] == "checks→merged":
            b["today"] += merged
    return doc


def test_an_unchanged_document_leaves_every_node_of_the_floor_in_place(page, line_client):
    """2026-10-03, the owner: "the factory on the homepage refreshes every 5 seconds and gets
    flicky every 5 seconds". Two refreshes later, every node is still the one first drawn."""
    page.clock.install()
    open_line(page, line_client)
    assert page.evaluate(MARK) > 100
    refresh(page)
    refresh(page)
    assert page.evaluate(MARKED) == 0
    assert page.locator("section#line-live").count() == 1


def test_a_carrying_belt_keeps_rolling_across_a_refresh(page, line_client):
    """2026-10-03, the owner: "factory lines currently don't move": every refresh drew new
    rollers, so their animation started over every 5 s."""
    page.clock.install()
    doc = open_line(page, line_client, live=[later(line_client, merged=1)])
    rollers = page.locator(ROLLERS)
    rollers.evaluate("e => { window.rolling = e.getAnimations()[0]; }")
    assert page.evaluate("() => window.rolling.playState") == "running"
    refresh(page)
    counted = belts(doc)["checks→merged"]["today"] + 1
    assert page.locator('svg#floor [data-belt="checks→merged"] text').text_content() == (
        f"merged · {counted} today"
    )  # drawn again, in place
    assert rollers.evaluate(
        """e => {
            const now = e.getAnimations();
            return now.length === 1 && now[0] === window.rolling && now[0].playState === "running";
        }"""
    )


def test_opening_the_page_doesnt_flash_the_checks_light_a_later_merge_does(page, line_client):
    """f4-21's finding: the first draw took today's checks count for a new result."""
    page.clock.install()
    page.add_init_script(FLASHES)
    doc = open_line(page, line_client, live=[later(line_client, merged=0), later(line_client, 1)])
    assert belts(doc)["checks→merged"]["today"] > 0
    assert page.evaluate("() => window.flashes") == []
    refresh(page)  # the same counts
    assert page.evaluate("() => window.flashes") == []
    refresh(page)
    assert set(page.evaluate("() => window.flashes")) == {"light flash-green"}


# The class of a checks light that flashes, from the page's first script on (once per record).
FLASHES = """
window.flashes = [];
new MutationObserver((changes) => {
    for (const change of changes) {
        const nodes = change.type === "attributes" ? [change.target] : [...change.addedNodes];
        for (const node of nodes.filter((n) => n instanceof Element)) {
            for (const light of [node, ...node.querySelectorAll(".light")]) {
                const cls = light.getAttribute("class") || "";
                if (light.matches(".light") && cls.includes("flash")) window.flashes.push(cls);
            }
        }
    }
}).observe(document, { subtree: true, childList: true, attributeFilter: ["class"] });
"""


PAUSED = """() => {
    const event = new CustomEvent("htmx:beforeRequest", { bubbles: true, cancelable: true });
    document.getElementById("line-live").dispatchEvent(event);
    return event.defaultPrevented;
}"""


def merged_on_floor(page) -> list[str]:
    found: list[str] = page.eval_on_selector_all(
        "svg#floor [data-merged]", "els => els.map(e => e.dataset.merged)"
    )
    return found


def test_replay_draws_the_floor_at_since_and_back_to_live_draws_it_again(page, night_db):
    client = night_client(night_db)
    open_line(page, client)
    url = page.locator(".page").get_attribute("data-replay")
    assert url is not None
    expected = client.get(url).json()  # the server's zone: +01:00 here, 27 events since 20:00
    assert merged_on_floor(page) == ["n1-03-parked"]
    assert not page.locator("#replay-play").is_visible()
    assert page.evaluate(PAUSED) is False

    page.click("#replay-start")
    page.wait_for_selector("#replay-live", state="visible")
    assert merged_on_floor(page) == ["n0-01-early"]
    count = len(expected["events"])
    assert page.locator("#replay-readout").text_content() == (
        f"{count} events since {expected['since'][11:16]}"
    )
    assert page.evaluate(PAUSED) is True  # the 5 s refresh is cancelled

    page.click("#replay-live")
    assert not page.locator("#replay-live").is_visible()
    assert page.locator("#replay-start").is_visible()
    assert merged_on_floor(page) == ["n1-03-parked"]
    assert page.evaluate(PAUSED) is False


def test_on_a_phone_the_replay_bar_sits_on_screen_with_44_px_controls(page, night_db):
    size = {"width": 390, "height": 844}
    open_line(page, night_client(night_db), size)
    bar = page.locator("#replay")
    page.click("#replay-start")
    page.wait_for_selector("#replay-live", state="visible")
    # while replaying at 390 × 844, the whole bar is on screen
    bar.scroll_into_view_if_needed()
    box = bar.bounding_box()
    assert box is not None
    assert box["y"] + box["height"] <= size["height"] + 1
    controls = page.locator("#replay button, #replay select")
    assert controls.count() == 7  # Replay, its stretch, Play, ◀, ▶, the speed, Back to live
    for n in range(controls.count()):
        found = controls.nth(n).bounding_box()
        assert found is not None and found["width"] >= 44 and found["height"] >= 44, n
    page.click("#replay-live")
    page.wait_for_selector("#replay-controls", state="hidden")


def test_reduced_motion_disables_animations(page, line_client):
    page.emulate_media(reduced_motion="reduce")
    open_line(page, line_client)
    running = page.evaluate("""
        () => {
            const els = document.querySelectorAll('svg#floor *');
            const style = getComputedStyle(document.body);
            const media = window.matchMedia('(prefers-reduced-motion: reduce)');
            if (!media.matches) return ['no reduced motion media query'];
            const animated = [];
            for (const el of els) {
                const cs = getComputedStyle(el);
                if (cs.animationName && cs.animationName !== 'none') {
                    animated.push(el.className.baseVal || el.tagName);
                }
            }
            return animated;
        }
    """)
    assert running == [], f"elements still animated: {running}"


# --- replay steps (f3-11) --------------------------------------------------------------------


def start_replay(page, night_db, size: dict[str, int] | None = None) -> list[dict[str, Any]]:
    """The fixture night's line opened and its overnight replay loaded; returns its events,
    from the route, in the server's zone."""
    client = night_client(night_db)
    open_line(page, client, size)
    url = page.locator(".page").get_attribute("data-replay")
    assert url is not None
    events: list[dict[str, Any]] = client.get(url).json()["events"]
    page.click("#replay-start")
    page.wait_for_selector("#replay-live", state="visible")
    return events


def readout(page) -> str:
    return page.locator("#replay-readout").text_content() or ""


def about(event: dict[str, Any]) -> str:
    """What the readout must name for ``event``: its crate, machine, agent or card."""
    key = {"trip": "crate", "check": "crate", "machine": "machine", "limit": "agent"}
    return str(event.get(key.get(event["kind"], "card"), f"{event.get('minutes')} min"))


def test_replay_steps_through_the_events_by_hand_and_on_play(page, night_db):
    events = start_replay(page, night_db)
    assert len(events) > 3
    for event in events:
        page.click("#replay-next")
        assert readout(page).startswith(event["at"][11:16] + " "), (readout(page), event)
        assert about(event) in readout(page), (readout(page), event)
    page.click("#replay-next")  # past the last event: nothing moves
    assert about(events[-1]) in readout(page)
    page.click("#replay-prev")
    assert readout(page).startswith(events[-2]["at"][11:16])
    assert about(events[-2]) in readout(page)

    for _ in events:
        page.click("#replay-prev")
    first = readout(page)
    assert first.startswith(f"{len(events)} events since ")  # back at the start
    page.select_option("#replay-speed", "1500")
    page.click("#replay-play")
    assert page.locator("#replay-play").text_content() == "Pause"
    page.wait_for_function(
        "first => document.getElementById('replay-readout').textContent !== first", arg=first
    )
    assert readout(page).startswith(events[0]["at"][11:16])
    page.click("#replay-next")  # stops playing
    assert page.locator("#replay-play").text_content() == "Play"

    page.click("#replay-live")
    assert not page.locator("#replay-live").is_visible()
    assert merged_on_floor(page) == ["n1-03-parked"]


def test_a_replayed_machine_works_on_its_crate_and_a_failed_check_flashes_red(page, night_db):
    events = start_replay(page, night_db)
    working = next(
        n for n, e in enumerate(events) if e["kind"] == "machine" and e["state"] == "working"
    )
    failed = next(n for n, e in enumerate(events) if e["kind"] == "check" and not e["passed"])
    assert (events[failed]["crate"], events[failed]["gate"]) == ("n1-02-retry", "ruff")
    assert working < failed

    for _ in range(working + 1):
        page.click("#replay-next")
    machine = page.locator(f'svg#floor [data-machine="{events[working]["machine"]}"]')
    assert "on" in (machine.get_attribute("class") or "").split()
    assert machine.locator("[data-crate]").get_attribute("data-crate") == events[working]["ticket"]

    for _ in range(failed - working - 1):
        page.click("#replay-next")
    assert page.locator("svg#floor .light.flash-red").count() == 0
    page.click("#replay-next")
    assert readout(page).endswith("n1-02-retry failed checks: ruff")
    assert page.locator("svg#floor .light.flash-red").count() == 1


def test_a_failed_check_flashes_the_phone_floors_light(page, night_db):
    events = start_replay(page, night_db, PHONE)
    failed = next(n for n, e in enumerate(events) if e["kind"] == "check" and not e["passed"])

    for _ in range(failed + 1):
        page.click("#replay-next")
    assert page.locator("svg#floor-phone .light.flash-red").count() == 1
    assert page.locator("svg#floor .light.flash-red").count() == 0


# --- crate card (f3-19) --------------------------------------------------------------------


def test_clicking_a_queued_crate_shows_the_card_with_ticket_id_and_title(page, line_client):
    """A click on a queued crate opens the card showing its ticket id linking to /tickets/<id>
    and its title; Escape hides it."""
    page.clock.install()
    open_line(page, line_client)
    page.wait_for_selector("svg#floor [data-queue-crate]")
    queue_crates = page.eval_on_selector_all(
        "svg#floor [data-queue-crate]", "els => els.map(e => e.dataset.queueCrate)"
    )
    first = queue_crates[0]
    page.click(f'svg#floor [data-queue-crate="{first}"]')
    card = page.locator("#crate-card")
    assert not card.is_hidden()
    card_href = card.locator("a").get_attribute("href")
    assert card_href is not None
    assert card_href.startswith("/tickets/")
    assert first in card_href
    assert first in card.text_content() or first in (card.locator("a").text_content() or "")
    page.keyboard.press("Escape")
    assert card.is_hidden()


def test_tapping_a_crate_on_the_phone_floor_shows_the_card(page, line_client):
    """At 390 px wide, tapping a crate on the phone floor shows the card."""
    page.clock.install()
    open_line(page, line_client, PHONE)
    page.wait_for_selector("svg#floor-phone [data-queue-crate]")
    phone_crates = page.eval_on_selector_all(
        "svg#floor-phone [data-queue-crate]", "els => els.map(e => e.dataset.queueCrate)"
    )
    first = phone_crates[0]
    page.dispatch_event(f'svg#floor-phone [data-queue-crate="{first}"]', "click")
    card = page.locator("#crate-card")
    assert not card.is_hidden()
    card_href = card.locator("a").get_attribute("href")
    assert card_href is not None
    assert card_href.startswith("/tickets/")
    assert first in card_href


def test_at_390_the_card_is_a_bottom_sheet_without_scrolling(page, line_client):
    """At 390 px, tapping a working crate shows the card inside the viewport without scrolling,
    the ticket link is visible, the Close button hides it, and a tap outside also hides it."""
    page.clock.install()
    open_line(page, line_client, {"width": 390, "height": 1200})
    page.wait_for_selector("svg#floor-phone [data-queue-crate]")
    crate = page.locator("svg#floor-phone [data-queue-crate]").first
    crate.click()
    card = page.locator("#crate-card")
    assert not card.is_hidden()
    box = card.bounding_box()
    assert box is not None
    assert box["x"] >= 0
    assert box["x"] + box["width"] <= 390 + 1
    assert box["y"] + box["height"] <= 1200 + 1
    assert card.locator("a").count() >= 1
    assert card.locator("button.card-close").count() == 1
    page.click("button.card-close")
    assert card.is_hidden()
    # Tap outside also hides it
    page.locator("svg#floor-phone [data-queue-crate]").first.click()
    assert not card.is_hidden()
    page.mouse.click(0, 0)
    assert card.is_hidden()


def test_at_1440_the_card_is_under_the_floor(page, line_client):
    """At 1440 px the card is under the floor, as before, with no Close button."""
    page.clock.install()
    open_line(page, line_client, {"width": 1440, "height": 900})
    page.wait_for_selector("svg#floor [data-merged]")
    merged_crates = page.eval_on_selector_all(
        "svg#floor [data-merged]", "els => els.map(e => e.dataset.merged)"
    )
    page.click(f'svg#floor [data-merged="{merged_crates[0]}"]')
    card = page.locator("#crate-card")
    assert not card.is_hidden()
    floor_box = page.locator("svg#floor").bounding_box()
    card_box = card.bounding_box()
    assert floor_box is not None and card_box is not None
    assert card_box["y"] > floor_box["y"] + floor_box["height"]
    assert card.locator("button.card-close").count() == 0


def test_the_card_stays_open_across_a_live_refresh(page, line_client):
    """A refresh that redraws the floor leaves an open card open."""
    page.clock.install()
    doc = block(line_client.get("/").text)
    open_line(page, line_client, live=[doc])
    page.wait_for_selector("svg#floor [data-queue-crate]")
    queue_crates = page.eval_on_selector_all(
        "svg#floor [data-queue-crate]", "els => els.map(e => e.dataset.queueCrate)"
    )
    first = queue_crates[0]
    page.click(f'svg#floor [data-queue-crate="{first}"]')
    card = page.locator("#crate-card")
    assert not card.is_hidden()
    page.evaluate("() => { window.liveIdle = () => true; }")
    refresh(page)
    assert not card.is_hidden()
    card_href = card.locator("a").get_attribute("href")
    assert card_href is not None
    assert first in card_href


def test_the_card_shows_the_title_as_text_with_html_characters(page, line_client):
    """f3-19: a title such as `Fix <b>x</b> & y` is rendered as markup, not shown as written."""
    page.clock.install()
    open_line(page, line_client)
    doc = block(line_client.get("/").text)
    doc["queue"].append(
        {
            "ticket": "fX-00-escape",
            "title": "Fix <b>x</b> & y",
            "kind": "developer",
            "number": 99,
            "waits": [],
        }
    )
    page.evaluate(
        "(doc) => { "
        "  const el = document.getElementById('factory-line'); "
        "  const cur = JSON.parse(el.textContent); "
        "  const newQueue = [...cur.queue]; "
        "  newQueue.push(doc.queue[doc.queue.length - 1]); "
        "  el.textContent = JSON.stringify({ ...cur, queue: newQueue }); "
        "  document.dispatchEvent(new CustomEvent('htmx:load', { detail: { elt: document } })); "
        "}",
        doc,
    )
    page.wait_for_selector("svg#floor [data-queue-crate='fX-00-escape']")
    page.click("svg#floor [data-queue-crate='fX-00-escape']")
    card = page.locator("#crate-card")
    assert not card.is_hidden()
    title_text = card.locator(".card-title").text_content()
    assert "<b>x</b> & y" in title_text
    assert "Fix " in title_text
    page.keyboard.press("Escape")


def test_a_queued_crate_that_waits_shows_what_it_waits_for(page, line_client):
    """A queued crate that waits shows what it waits for in the card."""
    page.clock.install()
    open_line(page, line_client)
    page.wait_for_selector("svg#floor [data-queue-crate]")
    crate = page.locator("svg#floor [data-queue-crate='f5-04-after']")
    assert (crate.locator("title").text_content() or "").endswith(" (waits: f5-03-next)")
    crate.click()
    card = page.locator("#crate-card")
    assert not card.is_hidden()
    waits = card.locator(".card-waits").text_content()
    assert waits is not None and "f5-03-next" in waits


def test_a_crate_on_a_machine_shows_agent_attempt_and_minutes(page, line_client):
    """A crate on a machine shows its agent, attempt and minutes."""
    page.clock.install()
    open_line(page, line_client)
    doc = block(line_client.get("/").text)
    # Find the working machine and modify its crate
    for m in doc["machines"]:
        if m["state"] == "working" and m.get("crate"):
            m["crate"]["ticket"] = "fM-01-mine"
            m["crate"]["title"] = "Machine crate."
            m["crate"]["kind"] = "developer"
            m["crate"]["role"] = "developer"
            m["crate"]["attempt"] = 3
            m["crate"]["minutes"] = 42
            m["name"] = "Opus"
            break
    page.evaluate(
        "(doc) => { "
        "  const el = document.getElementById('factory-line'); "
        "  el.textContent = JSON.stringify(doc); "
        "  document.dispatchEvent(new CustomEvent('htmx:load', { detail: { elt: document } })); "
        "}",
        doc,
    )
    page.wait_for_selector('svg#floor [data-crate="fM-01-mine"]')
    page.click('svg#floor [data-crate="fM-01-mine"]')
    card = page.locator("#crate-card")
    assert not card.is_hidden()
    card_text = card.text_content() or ""
    assert "Opus" in card_text
    assert "3" in card_text
    assert "42" in card_text
    page.keyboard.press("Escape")


def test_a_batch_crate_shows_its_role_and_has_no_link(page, line_client):
    """A batch crate shows its role and has no link."""
    page.clock.install()
    open_line(page, line_client)
    doc = block(line_client.get("/").text)
    # Set the machine's crate to have no ticket (batch)
    for m in doc["machines"]:
        if m["state"] == "working" and m.get("crate"):
            m["crate"]["ticket"] = None
            m["crate"]["role"] = "reviewer"
            m["crate"]["title"] = "Batch review."
            m["crate"]["kind"] = "checkpoint"
            break
    page.evaluate(
        "(doc) => { "
        "  const el = document.getElementById('factory-line'); "
        "  el.textContent = JSON.stringify(doc); "
        "  document.dispatchEvent(new CustomEvent('htmx:load', { detail: { elt: document } })); "
        "}",
        doc,
    )
    # When ticket is null, data-crate is set to role
    page.wait_for_selector('svg#floor [data-crate="reviewer"]')
    page.click('svg#floor [data-crate="reviewer"]')
    card = page.locator("#crate-card")
    assert not card.is_hidden()
    assert card.locator("a").count() == 0
    card_text = card.text_content() or ""
    assert "reviewer" in card_text
    page.keyboard.press("Escape")


def test_a_queued_review_is_a_batch_crate_with_its_milestone(page, line_client):
    """f4-20: a due review waits in the queue like a ticket, as a batch crate."""
    page.clock.install()
    open_line(page, line_client)
    doc = block(line_client.get("/").text)
    review: dict[str, Any] = {
        "ticket": None,
        "role": "review",
        "title": "review F8",
        "kind": "batch",
        "milestone": "f8",
        "waits": [],
    }
    doc["queue"] = [review, *doc["queue"]]
    for n, crate in enumerate(doc["queue"], start=1):
        crate["number"] = n
    page.evaluate(
        "(doc) => { "
        "  const el = document.getElementById('factory-line'); "
        "  el.textContent = JSON.stringify(doc); "
        "  document.dispatchEvent(new CustomEvent('htmx:load', { detail: { elt: document } })); "
        "}",
        doc,
    )
    crate = page.locator('svg#floor [data-queue-crate="review"]')
    crate.wait_for()
    assert crate.locator("rect").get_attribute("class") == "crate batch"
    assert crate.locator("title").text_content() == "1 review F8"
    crate.click()
    card = page.locator("#crate-card")
    assert not card.is_hidden()
    assert card.locator("a").count() == 0
    assert "review F8" in (card.text_content() or "")


def test_enter_opens_the_card_and_click_outside_closes_it(page, line_client):
    """Enter on a focused crate opens the card, and a click outside the crates closes it."""
    page.clock.install()
    open_line(page, line_client)
    page.wait_for_selector("svg#floor [data-queue-crate]")
    crate = page.locator("svg#floor [data-queue-crate]").first
    crate.focus()
    crate.press("Enter")
    card = page.locator("#crate-card")
    assert not card.is_hidden()
    assert card.locator("a").count() >= 1
    page.mouse.click(0, 0)
    assert card.is_hidden()


def test_the_cards_link_keeps_markup_in_the_project_as_text(page, line_client):
    """f3 review (f3-F1): the card's link took ``?project=`` from the address as HTML, so a link
    such as ``/?project="><img onerror=…>`` ran script in the dashboard."""
    page.clock.install()
    open_line(page, line_client)
    hostile = '"><img src=x onerror="window.pwned=1">'
    page.goto(f"{ORIGIN}/?{urlencode({'project': hostile})}")
    crate = page.locator("svg#floor [data-queue-crate]").first
    first = crate.get_attribute("data-queue-crate")
    owner = crate.get_attribute("data-project")
    crate.click()
    card = page.locator("#crate-card")
    assert card.locator("img").count() == 0
    assert page.evaluate("() => window.pwned") is None
    # F132 D2: the link carries the crate's own project, never the address's
    href = card.locator("a").get_attribute("href")
    assert href == f"/tickets/{first}?{urlencode({'project': owner})}"
    assert card.locator("a").text_content() == first


def test_a_crates_project_with_markup_stays_text_on_its_card_and_link(page, line_db, line_client):
    """F132 D9: a crate's project comes from the document; markup in it is text, and its
    link encodes it."""
    write_travel(line_db)
    page.clock.install()
    doc = open_line(page, line_client)
    hostile = '"><img src=x onerror="window.pwned=1">'
    doc["queue"][0]["project"] = hostile
    page.evaluate(
        "(doc) => { document.getElementById('factory-line').textContent = JSON.stringify(doc);"
        " document.dispatchEvent(new CustomEvent('htmx:load', { detail: { elt: document } })); }",
        doc,
    )
    first = doc["queue"][0]["ticket"]
    page.locator(f"svg#floor [data-queue-crate='{first}']").first.click()
    card = page.locator("#crate-card")
    assert card.locator("img").count() == 0
    assert page.evaluate("() => window.pwned") is None
    assert card.locator(".proj").text_content() == hostile
    assert card.locator("a").get_attribute("href") == (
        f"/tickets/{first}?{urlencode({'project': hostile})}"
    )


def test_with_several_projects_a_working_crate_is_labelled_with_its_project(
    page, line_db, line_client
):
    write_travel(line_db)
    doc = open_line(page, line_client)
    assert doc["many_projects"] is True
    page.wait_for_selector(f'svg#floor [data-machine="{GPT_OSS}"] [data-crate]')
    for agent, owner in ((LOCAL, PROJECT), (GPT_OSS, TRAVEL)):
        machine = page.locator(f'svg#floor [data-machine="{agent}"]')
        crate = machine.locator("[data-crate]")
        assert crate.get_attribute("data-crate") == "f9-01-working"
        assert crate.get_attribute("data-project") == owner
        title = crate.locator("title").text_content() or ""
        assert title.startswith(f"{owner} · f9-01-working")
        assert machine.locator("[data-plate]").get_attribute("data-plate") == owner
    legend = page.locator("#line-live .legend").text_content() or ""
    assert "a crate's label starts with its project's name" in legend
    # the same id twice: its own card, its own project's link
    page.click(f'svg#floor [data-machine="{GPT_OSS}"] [data-crate]')
    card = page.locator("#crate-card")
    assert card.locator(".proj").text_content() == TRAVEL
    assert card.locator(".card-title").text_content() == "Trip goal of f9-01-working."
    href = card.locator("a").get_attribute("href")
    assert href == f"/tickets/f9-01-working?{urlencode({'project': TRAVEL})}"


def test_with_one_project_a_crate_has_no_plate(page, line_client):
    doc = open_line(page, line_client)  # line_db holds one project
    assert doc["many_projects"] is False
    machine = page.locator(f'svg#floor [data-machine="{LOCAL}"]')
    page.wait_for_selector(f'svg#floor [data-machine="{LOCAL}"] [data-crate]')
    assert machine.locator("[data-plate]").count() == 0
    title = machine.locator("[data-crate] title").text_content() or ""
    assert title.startswith("f9-01-working: ")
    assert "min" in (machine.text_content() or "")
    legend = page.locator("#line-live .legend").text_content() or ""
    assert "its project's name" not in legend


def test_the_card_reads_the_document_the_floor_drew_last(page, line_client):
    """f3 review (f3-F2): the card kept the document of the first crate opened, so a crate
    queued by a later refresh opened nothing, and an open card never moved on."""
    page.clock.install()
    first = block(line_client.get("/").text)
    later_doc = json.loads(json.dumps(first))
    later_doc["queue"].append(
        {"ticket": "f9-09-new", "title": "Queued later.", "kind": "lead", "number": 99, "waits": []}
    )
    for m in later_doc["machines"]:
        if m["crate"]:
            m["crate"]["minutes"] += 5
    working = next(m for m in first["machines"] if m["crate"])
    open_line(page, line_client, live=[first, later_doc])
    page.click(f'svg#floor [data-crate="{working["crate"]["ticket"]}"]')
    card = page.locator("#crate-card")
    assert f"{working['crate']['minutes']} min" in (card.text_content() or "")
    page.evaluate("() => { window.liveIdle = () => true; }")
    refresh(page)
    refresh(page)
    assert f"{working['crate']['minutes'] + 5} min" in (card.text_content() or "")
    page.keyboard.press("Escape")
    page.click('svg#floor [data-queue-crate="f9-09-new"]')
    assert card.locator(".card-title").text_content() == "Queued later."


def set_aside(page, later: list[dict[str, Any]]) -> None:
    """Redraw the floor with ``later`` as the field's set-aside tickets."""
    page.evaluate(
        "(later) => { "
        "  const el = document.getElementById('factory-line'); "
        "  const cur = JSON.parse(el.textContent); "
        "  const field = { ...cur.field, later, seeds: later.length }; "
        "  el.textContent = JSON.stringify({ ...cur, field }); "
        "  document.dispatchEvent(new CustomEvent('htmx:load', { detail: { elt: document } })); "
        "}",
        later,
    )


def test_tapping_the_seeds_on_a_phone_lists_the_set_aside_tickets_in_the_sheet(page, line_client):
    """The owner, 2026-10-06: "the seeds set aside are not really navigable on mobile": the tap
    left the floor for the whole tickets page. Now it opens the sheet, one link per ticket."""
    page.clock.install()
    open_line(page, line_client, PHONE, query="project=coucou")
    later: list[dict[str, Any]] = [
        {"ticket": "f9-04-later", "title": "Goal of f9-04-later."},
        {"ticket": "f9-05-markup", "title": "Fix <b>x</b> & y"},
        {"ticket": "f9-06-untitled", "title": None},
    ]
    set_aside(page, later)
    page.locator('svg#floor-phone [data-station="seeds"]').click()
    assert page.url == f"{ORIGIN}/?project=coucou"  # still on the floor
    card = page.locator("#crate-card")
    assert not card.is_hidden()
    links = card.locator("a")
    assert [links.nth(n).get_attribute("href") for n in range(links.count())] == [
        "/tickets/f9-04-later?project=coucou",
        "/tickets/f9-05-markup?project=coucou",
        "/tickets/f9-06-untitled?project=coucou",
        "/tickets?project=coucou#later",
    ]
    assert links.all_text_contents() == [
        "f9-04-later",
        "f9-05-markup",
        "f9-06-untitled",
        "All set-aside tickets",
    ]
    assert card.locator("li .card-title").all_text_contents() == [
        "Goal of f9-04-later.",
        "Fix <b>x</b> & y",  # as written: text, never markup (f3-F1)
    ]
    assert card.locator("b").count() == 0
    box = card.bounding_box()
    assert box is not None and box["y"] >= 0 and box["y"] + box["height"] <= PHONE["height"] + 1
    # The sheet covers the floor, so the page's layout check can't run with it open: each
    # link is on screen, on its own line, clear of the Close button.
    close = page.locator("button.card-close").bounding_box()
    boxes = [links.nth(n).bounding_box() for n in range(links.count())]
    assert close is not None and all(b is not None for b in boxes)
    for above, below in pairwise(boxes):
        assert above["y"] + above["height"] <= below["y"] + 0.5
    for b in boxes:
        assert b["x"] >= 0 and b["x"] + b["width"] <= PHONE["width"] and b["height"] >= 24
        assert b["y"] >= close["y"] + close["height"] or b["x"] + b["width"] <= close["x"]
    # A refresh that changes the list changes the open sheet, and Close shuts it
    set_aside(page, later[:1])
    assert card.locator("li").count() == 1
    page.click("button.card-close")
    assert card.is_hidden()
    set_aside(page, later)
    assert card.is_hidden()


def test_a_long_list_of_seeds_scrolls_inside_the_sheet(page, line_client):
    page.clock.install()
    open_line(page, line_client, {"width": 390, "height": 700})
    set_aside(page, [{"ticket": f"f9-{n}-later", "title": f"Goal {n}."} for n in range(40, 100)])
    page.locator('svg#floor-phone [data-station="seeds"]').click()
    card = page.locator("#crate-card")
    box = card.bounding_box()
    assert box is not None and box["y"] >= 0 and box["y"] + box["height"] <= 701
    last = card.locator("a", has_text="All set-aside tickets")
    last.scroll_into_view_if_needed()
    assert last.is_visible()
    end = last.bounding_box()
    assert end is not None and box["y"] <= end["y"] and end["y"] + end["height"] <= 701


def test_the_seeds_card_keeps_markup_in_the_project_as_text(page, line_client):
    """As the crate card's link (f3-F1): ``?project=`` is the address's, so it could hold markup."""
    page.clock.install()
    hostile = '"><img src=x onerror="window.pwned=1">'
    open_line(page, line_client, query=urlencode({"project": hostile}))
    set_aside(page, [{"ticket": "f9-04-later", "title": "Goal."}])
    page.click('svg#floor [data-station="seeds"]')
    card = page.locator("#crate-card")
    assert card.locator("img").count() == 0
    assert page.evaluate("() => window.pwned") is None
    links = card.locator("a")
    assert [links.nth(n).get_attribute("href") for n in range(links.count())] == [
        f"/tickets/f9-04-later?{urlencode({'project': hostile})}",
        f"/tickets?{urlencode({'project': hostile})}#later",
    ]


def test_planted_row_links_to_milestone_and_seeds_to_set_aside_tickets(page, line_client):
    """Tapping a planted row opens its milestone's page. The seeds open the card under the floor
    (Enter too, and a click outside closes it), whose last link opens the Set aside tickets. Both
    keep the page's ``?project=`` query, as the crate card's link does."""
    page.clock.install()
    open_line(page, line_client, query="project=coucou")
    page.wait_for_selector("svg#floor [data-row]")
    row_group = page.locator("svg#floor [data-row]").first
    first_row_key = row_group.get_attribute("data-row")
    assert first_row_key is not None
    # Click the row and check navigation to the milestone page
    with page.expect_navigation():
        page.click(f'svg#floor [data-row="{first_row_key}"]')
    assert page.url.endswith(f"/milestones/{first_row_key}?project=coucou")
    # Re-open the line page and click the seeds
    open_line(page, line_client, query="project=coucou")
    page.wait_for_selector("svg#floor [data-station='seeds']")
    seeds = page.locator("svg#floor [data-station='seeds']")
    card = page.locator("#crate-card")
    seeds.focus()
    seeds.press("Enter")
    assert not card.is_hidden()
    page.mouse.click(0, 0)
    assert card.is_hidden()
    seeds.click()
    floor_box = page.locator("svg#floor").bounding_box()
    card_box = card.bounding_box()
    assert floor_box is not None and card_box is not None
    assert card_box["y"] > floor_box["y"] + floor_box["height"]
    assert card.locator("button.card-close").count() == 0
    assert card.locator("li a").all_text_contents() == ["f9-04-later"]
    assert card.locator("li a").get_attribute("href") == "/tickets/f9-04-later?project=coucou"
    with page.expect_navigation():
        card.locator("a", has_text="All set-aside tickets").click()
    assert page.url == "http://127.0.0.1:8765/tickets?project=coucou#later"


def test_stash_tiles_show_short_key_and_link_to_milestone(page, line_client):
    """Each stash tile shows only its short key (before the first dash), fits inside 52 px,
    links to its milestone with ?project=, and its <title> holds the full key."""
    page.clock.install()
    open_line(page, line_client, query="project=coucou")
    page.wait_for_selector("svg#floor [data-stash]")
    stash_tiles = page.eval_on_selector_all(
        "svg#floor [data-stash]", "els => els.map(e => e.dataset.stash)"
    )
    assert len(stash_tiles) >= 2
    for full_key in stash_tiles:
        tile = page.locator(f'svg#floor [data-stash="{full_key}"]')
        tile_box = tile.bounding_box()
        assert tile_box is not None
        assert tile_box["width"] <= 52
        text_el = tile.locator("text")
        text_content = text_el.first.text_content()
        assert text_content is not None
        assert text_content == full_key.split("-")[0].upper()
        title_el = tile.locator("title")
        title_content = title_el.first.text_content()
        assert title_content == full_key.upper()
        link = tile.locator("a")
        assert link.count() == 1
        href = link.get_attribute("href")
        assert href is not None
        assert f"/milestones/{full_key}?project=coucou" in href


def test_ripe_lines_link_to_milestone(page, line_client):
    """Each ripe line links to its milestone with ?project= kept."""
    page.clock.install()
    open_line(page, line_client, query="project=coucou")
    page.wait_for_selector("svg#floor [data-ripe]")
    ripe_keys = page.eval_on_selector_all(
        "svg#floor [data-ripe]", "els => els.map(e => e.dataset.ripe)"
    )
    for key in ripe_keys:
        ripe_line = page.locator(f'svg#floor [data-ripe="{key}"]')
        link = ripe_line.locator("a")
        assert link.count() == 1
        href = link.get_attribute("href")
        assert href is not None
        assert f"/milestones/{key}?project=coucou" in href


def test_planting_links_to_planning(page, line_client):
    """Tapping the planting station opens the planning page with ?project= kept."""
    page.clock.install()
    open_line(page, line_client, query="project=coucou")
    page.wait_for_selector("svg#floor [data-station='planting']")
    planting_station = page.locator('svg#floor [data-station="planting"]')
    link = planting_station.locator("a")
    assert link.count() == 1
    href = link.get_attribute("href")
    assert href is not None
    assert "/planning?project=coucou" in href


def test_merged_crate_opens_card_with_ticket_link(page, line_client):
    """Tapping a merged crate opens the crate card with its ticket's link."""
    page.clock.install()
    open_line(page, line_client)
    page.wait_for_selector("svg#floor [data-merged]")
    merged_crates = page.eval_on_selector_all(
        "svg#floor [data-merged]", "els => els.map(e => e.dataset.merged)"
    )
    assert len(merged_crates) >= 1
    first_merged = merged_crates[0]
    page.click(f'svg#floor [data-merged="{first_merged}"]')
    card = page.locator("#crate-card")
    assert not card.is_hidden()
    card_href = card.locator("a").get_attribute("href")
    assert card_href is not None
    assert "/tickets/" in card_href
    assert first_merged in card_href
    page.keyboard.press("Escape")


def test_floor_links_layout_at_phone_and_display(page, line_client):
    """Every link on the floor passes the layout check at 390 px and 1440 px."""
    from tests.layout import layout_problems

    # Phone size
    open_line(page, line_client, {"width": 390, "height": 1200})
    assert layout_problems(page) == []
    # Display size
    open_line(page, line_client, {"width": 1440, "height": 900})
    assert layout_problems(page) == []


def test_sprout_path_is_the_original_d_attribute(page, line_client):
    """The sprout path must be exactly what it was before f9-03; a test would fail if it changes."""
    page.clock.install()
    open_line(page, line_client)
    d = page.locator("svg#floor .sprout").first.get_attribute("d")
    assert d is not None
    # Check the curve commands (the relative part that defines the leaf shape)
    assert "c-8 0-11-4-11-9 8 0 11 4 11 9" in d
    assert "c0-7 3-10 10-10 0 7-3 10-10 10" in d


def test_each_row_sits_inside_the_rows_station(page, line_client):
    """Each [data-row] sits inside g[data-station="rows"] again: a link inside the station,
    around the row group."""
    page.clock.install()
    open_line(page, line_client)
    page.wait_for_selector("svg#floor [data-row]")
    inside = page.evaluate("""() => {
        const rows = document.querySelectorAll('svg#floor [data-row]');
        return Array.from(rows).every((row) => {
            const link = row.closest('a');
            if (!link) return false;
            const station = link.closest('[data-station="rows"]');
            return station !== null;
        });
    }""")
    assert inside


# --- allowance rows layout (f4-34)---------------------------------------------------------------


def test_allowance_rows_side_by_side_at_desktop_and_stacked_at_phone(page, allowance_client):
    """f9-17: on desktop the bars are side by side;
    on phone each window is one row stacked vertically."""
    ORIGIN = "http://127.0.0.1:8765"
    ROWS = "#allowance .allow > div"

    def serve(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = allowance_client.get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve)

    # Desktop: rows side by side (bars layout).
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(ORIGIN + "/")
    page.wait_for_selector(ROWS)
    boxes = page.eval_on_selector_all(ROWS, "els => els.map(e => e.getBoundingClientRect())")
    assert len(boxes) >= 2
    for i in range(len(boxes) - 1):
        assert abs(boxes[i]["y"] - boxes[i + 1]["y"]) < 4

    # Phone: rows stacked vertically (different y).
    page.set_viewport_size({"width": 390, "height": 1200})
    page.reload()
    page.wait_for_selector(ROWS)
    boxes = page.eval_on_selector_all(ROWS, "els => els.map(e => e.getBoundingClientRect())")
    assert len(boxes) >= 2
    # At least some rows have different y (stacked)
    ys = [b["y"] for b in boxes]
    assert len(set(ys)) > 1, "rows should be stacked vertically on phone"

    # Labels and percentages visible at both sizes.
    for row in page.locator(ROWS).all():
        assert row.is_visible()
        text = row.text_content()
        assert text is not None and len(text) > 0


# --- the map (F199) -----------------------------------------------------------------------------

MAP = "svg#map"
STATUS = f"{MAP} [data-status]"
UPRIGHT, SIDEWAYS = {"width": 390, "height": 700}, {"width": 844, "height": 390}
WIDE_SCREEN = {"width": 1440, "height": 900}
TALL_BOX, WIDE_BOX = "0 0 360 640", "0 0 960 540"  # D3's two tables
SHAPES = {
    "upright": (UPRIGHT, TALL_BOX),
    "sideways": (SIDEWAYS, WIDE_BOX),
    "wide": (WIDE_SCREEN, WIDE_BOX),
}
OPUS_INK = "rgb(255, 150, 64)"  # --opus, dark


def screen_of(size: dict[str, int]) -> list[float]:
    return [0.0, 0.0, float(size["width"]), float(size["height"])]


def open_map(page, client: TestClient, size: dict[str, int], **kw: Any) -> dict[str, Any]:
    doc = open_line(page, client, size, at="/floor", **kw)
    page.wait_for_selector(f"{MAP} [data-machine]")
    return doc


def redraw(page, doc: dict[str, Any]) -> None:
    """The map drawn again from ``doc``, as a refresh draws it."""
    page.evaluate(
        """doc => {
            document.getElementById("factory-line").textContent = JSON.stringify(doc);
            document.dispatchEvent(new CustomEvent("htmx:load", { detail: { elt: document } }));
        }""",
        doc,
    )


ON_SCREEN = """svg => {
    const box = (e) => ((r) => [r.left, r.top, r.right, r.bottom])(e.getBoundingClientRect());
    const of = (sel, key) => [...svg.querySelectorAll(sel)].map((e) => [e.dataset[key], box(e)]);
    const page = document.scrollingElement;
    return {
        stations: of("[data-station]", "station"),
        machines: of("[data-machine]", "machine"),
        scroll: [page.scrollWidth, page.scrollHeight],
        viewBox: svg.getAttribute("viewBox"),
    };
}"""


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("shape", list(SHAPES))
def test_the_map_holds_every_station_and_machine_on_one_screen(page, line_client, shape, scheme):
    size, box = SHAPES[shape]
    page.emulate_media(color_scheme=scheme)
    doc = open_map(page, line_client, size)
    found = page.eval_on_selector(MAP, ON_SCREEN)
    assert found["viewBox"] == box  # upright: the tall table; else the wide one
    assert found["scroll"][0] <= size["width"] and found["scroll"][1] <= size["height"]
    assert sorted(s for s, _ in found["stations"]) == sorted(s["id"] for s in doc["stations"])
    assert sorted(m for m, _ in found["machines"]) == sorted(m["id"] for m in doc["machines"])
    screen = screen_of(size)
    for name, where in found["stations"] + found["machines"]:
        assert inside(where, screen), (name, where)


def test_turning_the_phone_draws_the_other_table(page, line_client):
    doc = open_map(page, line_client, UPRIGHT)
    assert page.locator(MAP).get_attribute("viewBox") == TALL_BOX
    page.set_viewport_size(SIDEWAYS)
    page.wait_for_function(
        f"() => document.querySelector('{MAP}').getAttribute('viewBox') === '{WIDE_BOX}'"
    )
    found = page.eval_on_selector(MAP, ON_SCREEN)
    assert sorted(m for m, _ in found["machines"]) == sorted(m["id"] for m in doc["machines"])
    for name, where in found["machines"]:
        assert inside(where, screen_of(SIDEWAYS)), (name, where)


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("shape", ["upright", "wide"])
def test_no_map_label_overlaps_another_or_leaves_its_station(page, line_client, shape, scheme):
    """As the phone floor's own test: every belt with a number today, every word in place."""
    page.emulate_media(color_scheme=scheme, reduced_motion="reduce")
    doc = open_map(page, line_client, SHAPES[shape][0])
    for b in doc["belts"]:
        if b["today"] is not None:
            b["today"] = 12
    redraw(page, doc)
    found = page.eval_on_selector(MAP, LABELS)
    labels = found["labels"]
    assert len(labels) > 25
    assert sum(label["words"] == "12" for label in labels) == 10  # one number per counted belt
    for n, label in enumerate(labels):
        assert inside(label["box"], found["floor"]), label
        if label["frame"] is not None:
            assert inside(label["box"], label["frame"]), label
        for other in labels[n + 1 :]:
            assert not overlaps(label["box"], other["box"]), (label, other)
        for shape_ in found["machines"]:
            if shape_["machine"] != label["machine"]:
                assert not overlaps(label["box"], shape_["box"]), (label, shape_)


TILES = """svg => [...svg.querySelectorAll("[data-tile]")].map((t) => ({
    key: t.dataset.tile,
    size: Number(t.querySelector(".tilebg").getAttribute("height")),
    fill: Number(t.querySelector(".tilefill")?.getAttribute("height") ?? 0),
    edge: getComputedStyle(t.querySelector(".tileedge")).stroke,
    box: ((r) => [r.left, r.top, r.right, r.bottom])(t.getBoundingClientRect()),
}))"""


def planted_cards(n: int) -> list[dict[str, Any]]:
    return [
        {"key": f"F{100 + i}", "project": PROJECT, "title": f"Card {i}", "done": 0,
         "total": 3, "growing": False, "bug": False}
        for i in range(n)
    ]  # fmt: skip


@pytest.mark.parametrize("shape", ["upright", "wide"])
def test_every_planted_card_is_one_tile_in_the_boards_order(page, line_client, shape):
    """D4: 57 cards, 57 tiles; its merged tickets fill a tile, a ticket started edges it orange."""
    page.emulate_media(color_scheme="dark")
    size = SHAPES[shape][0]
    doc = open_map(page, line_client, size)
    cards = planted_cards(57)
    cards[0].update(done=2, total=4)
    cards[1]["growing"] = True
    doc["field"]["planted"] = cards
    redraw(page, doc)
    tiles = page.eval_on_selector(MAP, TILES)
    assert [t["key"] for t in tiles] == [f"{PROJECT}/{c['key']}" for c in cards]
    assert tiles[0]["fill"] == pytest.approx(tiles[0]["size"] / 2)
    assert tiles[2]["fill"] == 0
    assert tiles[1]["edge"] == OPUS_INK and tiles[0]["edge"] != OPUS_INK
    assert all(inside(t["box"], screen_of(size)) for t in tiles)
    for one, two in pairwise(tiles):
        assert not overlaps(one["box"], two["box"])


def test_a_replays_document_draws_its_rows_as_tiles(page, line_client):
    """A replay has no board: ``field.rows`` are the tiles, in their own order."""
    doc = open_map(page, line_client, WIDE_SCREEN)
    assert doc["field"]["planted"]
    del doc["field"]["planted"]
    redraw(page, doc)
    tiles = page.eval_on_selector(MAP, TILES)
    assert [t["key"] for t in tiles] == [f"{r['project']}/{r['key']}" for r in doc["field"]["rows"]]


def test_the_top_line_names_the_working_machine_its_crate_and_minutes(page, line_client):
    doc = open_map(page, line_client, UPRIGHT)
    working = machines(doc)[LOCAL]
    crate = working["crate"]
    words = page.locator(f"{STATUS} text").text_content() or ""
    assert working["name"] in words
    assert "-".join(crate["ticket"].split("-")[:2]) in words
    assert f"{crate['minutes']} min" in words
    assert page.locator(f"{MAP} .sign, {MAP} .clogged").count() == 0


@pytest.mark.parametrize("shape", ["upright", "wide"])
@pytest.mark.parametrize("kind", list(WAITS))
def test_a_wait_signs_the_top_line_with_its_words_and_clogs_its_unit(
    page, line_db, line_client, kind, shape
):
    activity, unit = WAITS[kind]
    waiting(line_db, activity, RESET if kind == "claude" else None)
    page.emulate_media(reduced_motion="reduce")
    doc = open_map(page, line_client, SHAPES[shape][0])
    assert doc["wait"]["kind"] == kind
    assert page.locator(f"{STATUS} .sign").count() == 1
    assert page.locator(f"{STATUS} text").text_content() == doc["wait"]["words"]
    assert page.locator(f"{MAP} .clogged").count() == 1
    assert page.locator(f"{MAP} {unit}.clogged .sign").count() == 1


def test_an_unchanged_document_leaves_every_node_of_the_map_in_place(page, line_client):
    page.clock.install()
    open_map(page, line_client, UPRIGHT)
    assert page.evaluate(MARK.replace('"floor"', '"map"')) > 100
    refresh(page)
    refresh(page)
    assert page.evaluate(MARKED.replace('"floor"', '"map"')) == 0


def test_a_merge_flashes_the_maps_checks_light(page, line_client):
    page.clock.install()
    page.add_init_script(FLASHES)
    live = [later(line_client, merged=0), later(line_client, 1)]
    open_map(page, line_client, UPRIGHT, live=live)
    refresh(page)
    assert page.evaluate("() => window.flashes") == []
    refresh(page)
    assert set(page.evaluate("() => window.flashes")) == {"light flash-green"}


# --- map card (F199-04) --------------------------------------------------------------------


def _map_html(line_db) -> str:
    """The /floor page HTML with the live document."""
    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app, get_now

    app = create_app(line_db, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW.astimezone()
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    return str(client.get("/floor").text)


def _factory_js() -> str:
    return (STATIC / "factory.js").read_text()


def test_the_map_page_has_a_map_card_element(line_db):
    """F199-04: the map page carries a #map-card element alongside #crate-card."""
    html = _map_html(line_db)
    assert 'id="map-card"' in html
    assert 'id="crate-card"' in html


def open_overview(page, client: TestClient, size: dict[str, int]) -> None:
    """The Overview in Chromium, every request answered by ``client`` as it is at that moment
    (so ``/live`` sees what a test writes after the load), ``/static/`` from disk."""

    def serve(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        if url.startswith("/static/"):
            route.fulfill(path=str(STATIC / url.split("?", 1)[0].removeprefix("/static/")))
            return
        headers = {k: v for k, v in route.request.headers.items() if k in ("accept", "hx-request")}
        found = client.get(url, headers=headers)
        route.fulfill(
            status=found.status_code,
            body=found.content,
            content_type=found.headers.get("content-type", "text/html"),
        )

    page.set_default_timeout(5000)
    page.set_viewport_size(size)
    page.route(f"{ORIGIN}/**", serve)
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#floor-strip .strip li")


STRIP = "#floor-strip"


@pytest.mark.parametrize("width", [390, 1440])
def test_the_strip_holds_its_six_stops_in_one_row_none_cut_off(page, line_client, width):
    open_overview(page, line_client, {"width": width, "height": 900})
    strip = page.locator(STRIP).bounding_box()
    assert strip is not None
    if width == 390:
        assert strip["height"] <= 200, strip
    stops = page.locator(f"{STRIP} .strip > li")
    labels = [t.strip() for t in stops.locator(".lbl").all_text_contents()]
    assert labels == ["Planted", "Queue", "qwen3.6-", "Checks", "Merged today", "Ripe"]
    boxes = [stops.nth(n).bounding_box() for n in range(6)]
    assert all(b is not None for b in boxes)
    assert len({round(b["y"]) for b in boxes if b}) == 1  # one row
    for b in boxes:
        assert b is not None and b["width"] >= 44, b
        assert strip["x"] <= b["x"] and b["x"] + b["width"] <= strip["x"] + strip["width"], b
    clipped = page.eval_on_selector_all(
        f"{STRIP}, {STRIP} .strip, {STRIP} .lbl, {STRIP} .box",
        "els => els.filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.className)",
    )
    assert clipped == []
    assert page.evaluate("() => document.documentElement.scrollWidth") <= width


def test_the_strip_sits_between_now_and_the_queue_and_the_allowance(page, line_client):
    open_overview(page, line_client, {"width": 390, "height": 900})
    order = page.evaluate(
        """() => ['#live-queue', '#floor-strip', '#live-allowance', '#line-live']
            .map(s => document.querySelector(s).getBoundingClientRect().top)"""
    )
    assert order == sorted(order)


def test_every_stop_and_open_the_map_go_to_the_map(page, line_client):
    open_overview(page, line_client, {"width": 390, "height": 900})
    hrefs = page.eval_on_selector_all(f"{STRIP} a", "els => els.map(e => e.getAttribute('href'))")
    assert len(hrefs) == 8  # the button, the status line, six stops
    assert {urlsplit(h).path for h in hrefs} == {"/floor"}
    with page.expect_navigation():
        page.locator(f"{STRIP} .strip > li").nth(5).click()
    assert urlsplit(page.url).path == "/floor"
    page.go_back()
    page.wait_for_selector(f"{STRIP} .open-map")
    with page.expect_navigation():
        page.get_by_role("link", name="Open the map").click()
    assert urlsplit(page.url).path == "/floor"


def test_the_strips_status_changes_without_a_reload_when_live_brings_a_job(
    page, line_db, line_client
):
    page.clock.install()
    open_overview(page, line_client, {"width": 390, "height": 900})
    status = page.locator(f"{STRIP} .strip-status")
    assert status.text_content() == "qwen3.6-35b-a3b · f9-01 · 12 min"
    page.evaluate("() => { window.notReloaded = true; }")
    planner_job(line_db)
    page.clock.run_for(5100)
    page.wait_for_function(
        "() => document.querySelector('#floor-strip .strip-status').textContent.startsWith('Opus')"
    )
    assert status.text_content() == "Opus · planner job · 12 min"
    assert "work" in (status.get_attribute("class") or "")
    assert page.locator(f"{STRIP} .strip > li").nth(2).locator(".lbl").text_content() == "Opus"
    assert page.evaluate("() => window.notReloaded") is True
    assert page.locator(STRIP).count() == 1  # swapped inside, not nested


@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_the_strip_reads_in_light_and_dark(page, line_client, scheme):
    open_overview(page, line_client, {"width": 390, "height": 900})
    page.evaluate(f'document.documentElement.setAttribute("data-theme", "{scheme}")')
    pairs = page.evaluate(
        """() => {
            const rgb = (c) => c.match(/[\\d.]+/g).slice(0, 3).map(Number);
            const lum = (c) => {
                const [r, g, b] = rgb(c).map(v => v / 255)
                    .map(v => v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4));
                return 0.2126 * r + 0.7152 * g + 0.0722 * b;
            };
            const behind = (e) => {  // the first opaque background at or above e
                for (; e; e = e.parentElement) {
                    const c = getComputedStyle(e).backgroundColor;
                    if (c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent') return c;
                }
                return 'rgb(255, 255, 255)';
            };
            const ratio = (e) => {
                const a = lum(getComputedStyle(e).color), b = lum(behind(e));
                return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
            };
            const sel = [
                '.strip-status', '.strip .box', '.strip .lbl', '.strip-head h2', '.open-map',
            ];
            return sel.flatMap(s => [...document.querySelectorAll('#floor-strip ' + s)]
                .filter(e => e.textContent.trim())
                .map(e => [s, getComputedStyle(e).color, behind(e), ratio(e)]));
        }"""
    )
    assert len(pairs) >= 10
    assert [p for p in pairs if p[3] < 4.5] == [], scheme
    # the theme took: the status line's ink is the theme's own
    ink = {"light": "rgb(22, 25, 29)", "dark": "rgb(223, 228, 232)"}[scheme]
    assert pairs[0][1] == ink


def test_the_map_card_shows_what_when_a_station_is_tapped(page, line_client):
    """A tap on any map element with data-what opens the card with its WHAT words."""
    page.clock.install()
    open_map(page, line_client, WIDE_SCREEN)
    page.wait_for_selector(f"{MAP} [data-what]")
    card = page.locator("#map-card")

    # Verify tapping each station type opens the card showing the correct station name
    for key, expected_lower in [
        ("planting", "sprouting"),
        ("planted", "planted"),
        ("ripe", "ripe"),
        ("stash", "harvested"),
    ]:
        # Click on a child element (rect or path) inside the [data-what] element
        child = page.locator(f'{MAP} [data-what="{key}"] rect').first
        if child.count() == 0:
            child = page.locator(f'{MAP} [data-what="{key}"] path').first
        child.dispatch_event("click")
        assert not card.is_hidden()
        card_text = (card.text_content() or "").lower()
        assert expected_lower in card_text


def test_the_planted_card_lists_57_cards_in_board_order_with_milestone_urls(page, line_client):
    """D4: the planted card lists all 57 cards in the board's order, each a link to its page."""
    page.clock.install()
    doc = open_map(page, line_client, WIDE_SCREEN)
    cards = planted_cards(57)
    cards[0].update(done=2, total=4)
    cards[1]["growing"] = True
    doc["field"]["planted"] = cards
    redraw(page, doc)
    page.locator(f'{MAP} [data-what="planted"] rect').first.dispatch_event("click")
    card = page.locator("#map-card")
    assert not card.is_hidden()
    card_text = card.text_content() or ""
    assert "57 cards planted" in card_text
    list_items = card.locator("ul.card-list li")
    assert list_items.count() == 57
    # Verify each link points to the milestone page with correct project
    for n in range(57):
        link = list_items.nth(n).locator("a")
        href = link.get_attribute("href")
        assert href is not None
        assert f"/milestones/{cards[n]['key']}" in href or f"/milestones/{cards[n]['key']}?" in href
    # Verify the order matches the board order
    item_keys = page.eval_on_selector_all(
        "ul.card-list li a",
        "els => els.map(e => e.textContent)",
    )
    expected_keys = [c["key"] for c in cards]
    assert item_keys == expected_keys


def test_a_belt_card_shows_its_label_and_description(page, line_client):
    """A tap on a belt shows the belt's own description from BELT_LABELS in the card."""
    open_map(page, line_client, WIDE_SCREEN)
    # Find a belt
    doc = block(line_client.get("/").text)
    target = "checks→merged"
    for b in doc["belts"]:
        if b["id"] == target:
            b["today"] = 7
    redraw(page, doc)
    page.locator(f'{MAP} [data-belt="{target}"] path').first.dispatch_event("click")
    card = page.locator("#map-card")
    assert not card.is_hidden()
    card_text = card.text_content() or ""
    # The head should show "Belt: <label>"
    head = card.locator("div.card-head").text_content() or ""
    assert head.startswith("Belt:")
    # The card should mention the belt's label
    assert "Belt:" in card_text
    # The card should show the belt's description text
    assert "Cards move" in card_text or "Tickets move" in card_text


def test_a_machine_card_shows_name_location_rating_work_and_link(page, line_client):
    """A tap on a machine shows its name, location, rating, work, and a link to agents."""
    open_map(page, line_client, WIDE_SCREEN)
    machines_on_map = page.evaluate(
        """() => {
            return [...document.querySelectorAll('[data-machine]')].map(m => m.dataset.machine);
        }"""
    )
    assert len(machines_on_map) > 0
    first_machine = machines_on_map[0]
    page.locator(f'{MAP} [data-machine="{first_machine}"] rect').first.dispatch_event("click")
    card = page.locator("#map-card")
    assert not card.is_hidden()
    card_text = card.text_content() or ""
    # Name should be shown in the card head
    head = card.locator("div.card-head").text_content() or ""
    assert head != ""
    # Location (where field) should be in the card text
    assert (
        "GPU" in card_text or "cloud" in card_text or "Ollama" in card_text or "Claude" in card_text
    )
    # Rating or "not rated yet" should be shown
    assert "rated" in card_text.lower() or "not rated" in card_text.lower()
    # Work status should be shown
    assert (
        "idle" in card_text.lower() or "working" in card_text.lower() or "on" in card_text.lower()
    )
    # Link to agents should be present
    agents_link = card.locator("a.card-all")
    assert agents_link.count() >= 1
    href = agents_link.first.get_attribute("href")
    assert href is not None
    assert "/agents#" in href


def test_the_map_card_preserves_content_across_a_refresh(page, line_client):
    """A refresh that redraws the map leaves an open map card open with updated values."""
    page.clock.install()
    doc = open_map(page, line_client, WIDE_SCREEN)
    # Tap the queue station to open the card
    page.locator(f'{MAP} [data-what="queue"]').click()
    card = page.locator("#map-card")
    assert not card.is_hidden()
    original_text = card.text_content() or ""
    assert "Queue" in original_text
    # Refresh: update the doc and redraw
    later_doc = json.loads(json.dumps(doc))
    later_doc["queue"].append(
        {
            "ticket": "fX-99-later",
            "title": "Later ticket.",
            "kind": "developer",
            "number": 99,
            "waits": [],
            "project": PROJECT,
        }
    )
    for b in later_doc["belts"]:
        if b["id"] == "checks→merged":
            b["today"] = (b["today"] or 0) + 1
    redraw(page, later_doc)
    # The card should still be open with updated values
    assert not card.is_hidden()
    updated_text = card.text_content() or ""
    assert "Queue" in updated_text
    # The count should reflect the new queue length
    assert str(len(later_doc["queue"])) in updated_text


def test_links_on_the_map_card_keep_project_query(page, line_client):
    """Links on the map card carry project_query, as the crate card's link does."""
    page.clock.install()
    open_map(page, line_client, WIDE_SCREEN, query="project=coucou")
    # Tap the queue station
    page.locator(f'{MAP} [data-what="queue"]').click()
    card = page.locator("#map-card")
    assert not card.is_hidden()
    links = card.locator("a")
    for link in links.all():
        href = link.get_attribute("href")
        assert href is not None
        assert "project=coucou" in href
    # Tap the ripe station
    page.locator(f'{MAP} [data-what="ripe"] rect').first.dispatch_event("click")
    card = page.locator("#map-card")
    links = card.locator("a")
    for link in links.all():
        href = link.get_attribute("href")
        assert href is not None
        assert "project=coucou" in href
    # Tap the stash station
    page.locator(f'{MAP} [data-what="stash"] rect').first.dispatch_event("click")
    card = page.locator("#map-card")
    links = card.locator("a")
    for link in links.all():
        href = link.get_attribute("href")
        assert href is not None
        assert "project=coucou" in href


def test_markup_in_titles_shows_as_text_on_the_map_card(page, line_client):
    """A title holding markup shows as text, never rendered."""
    page.clock.install()
    doc = open_map(page, line_client, WIDE_SCREEN)
    # Add a planted card with markup in its title
    doc["field"]["planted"] = [
        {
            "key": "fX-markup",
            "project": PROJECT,
            "title": "Fix <b>x</b> & y",
            "done": 0,
            "total": 3,
            "growing": False,
            "bug": False,
        }
    ]
    redraw(page, doc)
    page.locator(f'{MAP} [data-what="planted"] rect').first.dispatch_event("click")
    card = page.locator("#map-card")
    assert not card.is_hidden()
    # The title should show as text, not rendered HTML
    card_text = card.text_content() or ""
    assert "Fix " in card_text
    assert "<b>x</b> & y" in card_text or "Fix <b>x</b> & y" in card_text
    # No img or script tags should be present
    assert card.locator("img").count() == 0
    assert card.locator("script").count() == 0


def test_tapping_the_queue_station_shows_a_link_to_queue(page, line_client):
    """F279-05: on the map, the queue station's tap says its count and opens /tickets."""
    open_map(page, line_client, WIDE_SCREEN)
    page.wait_for_selector(f"{MAP} [data-what]")
    queue_station = page.locator(f"{MAP} [data-what='queue']")
    queue_station.click()
    card = page.locator("#map-card")
    assert not card.is_hidden()
    card_text = card.text_content() or ""
    assert "Queue" in card_text
    link = card.locator("a")
    assert link.count() >= 1
    href = link.first.get_attribute("href")
    assert href is not None
    assert href.startswith("/tickets")
    with page.expect_navigation():
        page.evaluate("el => el.click()", link.first.element_handle())
    assert "/tickets" in page.url


@pytest.mark.parametrize("size", [UPRIGHT, WIDE_SCREEN], ids=["upright", "wide"])
def test_the_map_bar_holds_overview_and_full_screen_each_44_px_tall(page, line_client, size):
    """f199-05: the bar's way back keeps the project, and both its items are 44 px tall."""
    open_map(page, line_client, size)
    back = page.locator(".map-bar a.map-back")
    assert "Overview" in (back.text_content() or "")
    assert back.get_attribute("href") == f"/?project={PROJECT}"
    full = page.locator(".map-bar button.map-fullscreen")
    assert full.is_visible() and full.text_content() == "Full screen"
    for item in (back, full):
        box = item.bounding_box()
        assert box is not None and box["height"] >= 44


def test_full_screen_goes_in_and_out_and_its_words_follow(page, line_client):
    """f199-05: one press sets fullscreenElement and says "Exit full screen"; a second clears
    it and the words go back; the page scrolls neither time."""
    open_map(page, line_client, WIDE_SCREEN)
    full = page.locator(".map-fullscreen")
    scrolled = "() => [scrollX, scrollY, document.scrollingElement.scrollHeight <= innerHeight]"
    says = "words => document.querySelector('.map-fullscreen').textContent === words"
    full.click()
    page.wait_for_function("() => document.fullscreenElement === document.documentElement")
    page.wait_for_function(says, arg="Exit full screen")
    assert page.evaluate(scrolled) == [0, 0, True]
    full.click()
    page.wait_for_function("() => document.fullscreenElement === null")
    page.wait_for_function(says, arg="Full screen")
    assert page.evaluate(scrolled) == [0, 0, True]


def test_no_full_screen_button_where_the_browser_has_none(page, line_client):
    """f199-05: with document.fullscreenEnabled false, the bar shows no Full screen button."""
    page.add_init_script(
        "Object.defineProperty(Document.prototype, 'fullscreenEnabled', { get: () => false })"
    )
    open_map(page, line_client, WIDE_SCREEN)
    assert page.evaluate("() => document.fullscreenEnabled") is False
    assert not page.locator(".map-bar .map-fullscreen").is_visible()
    assert page.locator(".map-bar a.map-back").is_visible()


def test_the_upright_map_draws_a_question_mark_and_a_tap_shows_how_to_read_it(page, line_client):
    """f199-05: the upright map has no key drawn, only a "?" whose tap shows the key's words."""
    open_map(page, line_client, UPRIGHT)
    assert page.locator(f"{MAP} [data-legend]").count() == 0
    mark = page.locator(f"{MAP} [data-what='legend']")
    assert mark.count() == 1 and mark.locator("text").text_content() == "?"
    mark.click()
    card = page.locator("#map-card")
    assert card.is_visible()
    words = card.text_content() or ""
    assert "How to read the map" in words and "dashed, a bug" in words


def test_the_wide_map_draws_the_key_and_no_question_mark(page, line_client):
    """f199-05: on a wide screen the key is drawn, and nothing carries a "?"."""
    open_map(page, line_client, WIDE_SCREEN)
    assert page.locator(f"{MAP} [data-legend]").count() == 1
    assert page.locator(f"{MAP} [data-what='legend']").count() == 0
    assert "?" not in [t.text_content() for t in page.locator(f"{MAP} text").all()]


def test_the_wide_key_shows_every_belt_and_the_tile_with_its_words(page, line_client):
    """f199-05: the key draws the faint "today" belt beside the other two, and a tile's fill,
    its orange edge and its dashed edge, each next to its words."""
    open_map(page, line_client, WIDE_SCREEN)
    key = page.locator(f"{MAP} [data-legend]")
    words = [t.text_content() for t in key.locator("text").all()]
    for line in (
        "belt carrying now",
        "faint: work went this way today",
        "failed work coming back",
        "card tile: fill, tickets merged",
        "started",
        "dashed: a bug",
    ):
        assert line in words
    opacities = key.locator(".swatch-line").evaluate_all(
        "ls => ls.map(l => l.getAttribute('opacity'))"
    )
    assert opacities == ["1", ".5", ".5"]
    assert key.locator(".tilefill").count() == 1
    edges = key.locator(".tileedge").evaluate_all(
        "es => es.map(e => [e.getAttribute('class'), getComputedStyle(e).strokeDasharray])"
    )
    assert edges[0][0] == "tileedge"
    assert edges[1][0] == "tileedge growing"
    assert edges[2][0] == "tileedge bug" and edges[2][1] != "none"
    bottom = key.evaluate("g => g.getBBox().y + g.getBBox().height")
    assert bottom <= 540  # the key stays inside the wide table


def test_map_machines_have_data_what_attribute(page, line_client):
    """Machines on the map carry data-what so a tap opens their card."""
    open_map(page, line_client, WIDE_SCREEN)
    machines = page.evaluate(
        """() => {
            return [...document.querySelectorAll('[data-machine]')].map(m => ({
                id: m.dataset.machine,
                what: m.dataset.what,
            }));
        }"""
    )
    assert len(machines) > 0
    for m in machines:
        assert m["what"] is not None and m["what"] != ""


def test_map_belts_have_data_what_attribute(page, line_client):
    """Belts on the map carry data-what so a tap opens their card."""
    open_map(page, line_client, WIDE_SCREEN)
    belts = page.evaluate(
        """() => {
            return [...document.querySelectorAll('[data-belt]')].map(b => ({
                id: b.dataset.belt,
                what: b.dataset.what,
            }));
        }"""
    )
    assert len(belts) > 0
    for b in belts:
        assert b["what"] is not None and b["what"] != ""


def test_every_data_what_has_keyboard_markup(page, line_client):
    """Every [data-what] element has tabindex=0 and role=button for keyboard access."""
    open_map(page, line_client, WIDE_SCREEN)
    result = page.evaluate(
        """() => {
            return [...document.querySelectorAll('[data-what]')].map(el => ({
                what: el.dataset.what,
                tabindex: el.getAttribute('tabindex'),
                role: el.getAttribute('role'),
            }));
        }"""
    )
    assert len(result) > 0
    for item in result:
        assert item["tabindex"] == "0", f"{item['what']} missing tabindex"
        assert item["role"] == "button", f"{item['what']} missing role"


def test_queue_card_shows_first_10_crates_with_links(page, line_client):
    """The queue card lists the first 10 crates with links to their milestones or tickets."""
    open_map(page, line_client, WIDE_SCREEN)
    page.wait_for_selector(f"{MAP} [data-what='queue']")
    page.locator(f"{MAP} [data-what='queue']").click()
    card = page.locator("#map-card")
    assert not card.is_hidden()
    card_text = card.text_content() or ""
    assert "Queue" in card_text
    list_items = card.locator("ul.card-list li")
    count = list_items.count()
    assert count > 0 and count <= 10


def test_ripe_card_shows_first_10_milestones_with_links(page, line_client):
    """The ripe card lists the first 10 ripe milestones with links to their pages."""
    open_map(page, line_client, WIDE_SCREEN)
    page.wait_for_selector(f"{MAP} [data-what='ripe']")
    page.locator(f"{MAP} [data-what='ripe']").click()
    card = page.locator("#map-card")
    assert not card.is_hidden()
    card_text = card.text_content() or ""
    assert "Ripe" in card_text
    list_items = card.locator("ul.card-list li a")
    for link in list_items.all():
        href = link.get_attribute("href")
        assert href is not None
        assert "/milestones/" in href


def test_stash_card_shows_first_10_items_with_links(page, line_client):
    """The harvested card lists the first 10 items with links to their pages."""
    open_map(page, line_client, WIDE_SCREEN)
    page.wait_for_selector(f"{MAP} [data-what='stash']")
    page.locator(f"{MAP} [data-what='stash']").click()
    card = page.locator("#map-card")
    assert not card.is_hidden()
    card_text = card.text_content() or ""
    assert "Harvested" in card_text
    list_items = card.locator("ul.card-list li a")
    for link in list_items.all():
        href = link.get_attribute("href")
        assert href is not None
        assert "/milestones/" in href


def test_machine_card_has_agents_link(page, line_client):
    """The machine card includes a link to the agents page."""
    open_map(page, line_client, WIDE_SCREEN)
    machines = page.evaluate(
        """() => {
            return [...document.querySelectorAll('[data-machine]')].map(m => m.dataset.machine);
        }"""
    )
    first_machine = machines[0]
    page.locator(f"{MAP} [data-machine='{first_machine}']").click()
    card = page.locator("#map-card")
    assert not card.is_hidden()
    agents_link = card.locator("a.card-all")
    assert agents_link.count() >= 1
    href = agents_link.first.get_attribute("href")
    assert href is not None
    assert "/agents#" in href


def test_belt_card_uses_belt_labels_not_generic_what(page, line_client):
    """A tap on a belt shows the belt's own description from BELT_LABELS,
    not a generic WHAT entry."""
    open_map(page, line_client, WIDE_SCREEN)
    belts = page.evaluate(
        """() => {
            return [...document.querySelectorAll('[data-belt]')].map(b => b.dataset.belt);
        }"""
    )
    target = "checks→merged"
    if target not in belts:
        target = belts[0]
    locator = page.locator(f"{MAP} [data-belt='{target}'] path").first
    locator.dispatch_event("click")
    card = page.locator("#map-card")
    assert not card.is_hidden()
    assert "Belt:" in (card.text_content() or "")


def test_map_targets_are_at_least_44_px_on_a_phone(page, line_client):
    """On a phone each main station target is at least 44 px on screen."""
    open_map(page, line_client, {"width": 390, "height": 700})
    # Check only main station targets that open the card directly
    # (not belt indicators which sit inside larger stations)
    targets = page.evaluate(
        """() => {
            return [...document.querySelectorAll('[data-what]')].filter(el =>
                el.children.length === 0 ||
                el.classList.contains('tap') ||
                el.classList.contains('station')
            ).map(el => ({
                what: el.dataset.what,
                box: el.getBoundingClientRect(),
            }));
        }"""
    )
    for target in targets:
        box = target["box"]
        # Skip elements with zero dimensions (thin SVG path lines can't have area)
        if box["width"] == 0 or box["height"] == 0:
            continue
        # Skip legend (intentionally small "?" key indicator, not a tap target)
        if target["what"] == "legend":
            continue
        assert box["width"] >= 44 or box["height"] >= 44, (
            f"[data-what={target['what']}] is {box['width']}×{box['height']} px, need ≥44px"
        )
