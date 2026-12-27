"""Tests for ``factory_dashboard.line_page``: replay (f3-06) and its route."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from factory_dashboard.line import live_line
from factory_dashboard.line_page import replay
from factory_dashboard.queries import connect
from tests.factory_dashboard.conftest import LINE_NOW, LOCAL, OPUS, PROJECT
from tests.factory_dashboard.test_line import (
    GPT_OSS,
    SINCE,
    TRAVEL,
    TZ,
    UNTIL,
    london,
    machines,
    night,
    night_client,
    night_db,
    write_travel,
)

__all__ = ["london", "night_db"]  # fixtures, found here by name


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


def test_the_replay_route_serves_a_stretch_as_json(night_db):
    client = night_client(night_db)
    response = client.get("/line/replay", params={"since": SINCE.isoformat()})
    assert response.status_code == 200
    expected = json.loads(json.dumps(replayed(night_db, SINCE, UNTIL.astimezone())))
    assert response.json() == expected
    assert client.get("/line/replay", params={"since": "yesterday"}).status_code == 400
    late = {"since": UNTIL.isoformat(), "until": SINCE.isoformat()}
    assert client.get("/line/replay", params=late).status_code == 400
