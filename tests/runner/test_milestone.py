import json
import os
import re
import sqlite3
import sys
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from runner import (
    claude,
    claude_job,
    cli,
    dispatch,
    gates,
    loop,
    metrics,
    milestone,
    owner,
    procs,
    review_job,
    session,
    shots,
    waits,
)
from runner.agents import JobResult, Refusal
from runner.gates import GateResult
from runner.milestone import (
    Card,
    card,
    footer_fields,
    milestone_after,
    milestone_doc,
    milestone_metrics,
    milestone_summary,
    signoff_sections,
)
from runner.report import TaskRecord
from runner.session import close_session, open_session
from runner.state import State, load_state, save_state
from runner.tasks import append_footer
from tests.runner.conftest import THURSDAY, git, write_task
from tests.runner.test_loop import (
    FIVE_RESETS,
    _claude_at,
    _config,
    _result,
    _second_project,
)
from tests.runner.test_planner import _dropped


def test_footer_fields_reads_the_last_footer(tmp_path):
    path = write_task(tmp_path, "m1-01-a")
    append_footer(path, {"result": "escalated", "attempts": 3})
    append_footer(path, {"result": "done", "attempts": 1})
    assert footer_fields(path.read_text()) == {"result": "done", "attempts": "1"}


def test_milestone_metrics(repo):
    for folder, tid, attempts in [
        ("done", "m1-01-a", 1),
        ("done", "m1-02-b", 2),
        ("escalated", "m1-03-c", 3),
        ("done", "m2-01-d", 1),
    ]:
        path = write_task(repo / ".softfield" / "tasks" / folder, tid)
        append_footer(path, {"attempts": attempts, "tokens": 1000 * attempts})
    requeued = repo / ".softfield" / "tasks" / "done" / "m1-02-b.md"
    requeued.write_text(
        requeued.read_text().replace("attempts: 2", "result: escalated\nattempts: 2")
    )
    append_footer(requeued, {"attempts": 1, "tokens": 500})
    metrics = milestone_metrics(repo, "m1")
    # f0: m1-02-b was escalated, requeued and merged: 3 attempts in all, and it counts as escalated
    assert (metrics.done, metrics.escalated, sorted(metrics.attempts)) == (2, 2, [1, 3, 3])
    assert metrics.tasks == ["a", "b"]
    assert metrics.local_tokens == 1000 + 2000 + 500 + 3000  # every footer, requeues included
    assert round(metrics.escalation_rate, 2) == 0.67


def test_milestone_summary_without_a_start_tag(repo):
    assert "there's no `m7-start` yet" in milestone_summary(repo, "m7")


def test_a_milestone_stops_for_a_restart_before_the_review(repo, monkeypatch):
    monkeypatch.setattr(milestone, "work_queue", lambda s, milestone=None: True)
    monkeypatch.setattr(
        milestone, "review_milestone", lambda *a: pytest.fail("reviewed with stale code")
    )
    assert milestone.run_milestone(_config(repo), "m1", "HEAD") == milestone.RESTART


def test_no_review_while_tickets_wait_behind_a_blocked_one(repo, monkeypatch):
    """f1: f1-16 was blocked with 15 tickets behind it, and the runner went on to review the
    half-built milestone, spending its one review loop (ADR 12 item 10)."""
    write_task(repo / ".softfield" / "tasks" / "blocked", "m1-01-a")
    write_task(repo / ".softfield" / "tasks" / "ready", "m1-02-b", deps="[m1-01-a]")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tickets")
    monkeypatch.setattr(milestone, "work_queue", lambda s, milestone=None: False)
    monkeypatch.setattr(milestone, "review_milestone", lambda *a: pytest.fail("reviewed early"))
    stop = milestone.run_milestone(_config(repo), "m1", "HEAD")
    assert stop == milestone.PAUSED + "m1-02-b"


MILESTONE_DOC = """\
# Milestone 1: Photos for Mum

> **Status: in progress** (2026-09-30). Base: git tag `m1-start`.

## Outcome

- Mum sees photos.

## Decisions

- D1: none.

## Done when
- A photo shows.
- Tests pass.
"""

REVIEW_DOC = """\
# Milestone 1: review report

- **Status:** review done, waiting for sign-off.

## Sign-off sheet

### 1. What changed
Mum sees photos.

### 2. How to test it yourself
1. Send a photo.

### 3. Left for later
- Albums.

### 4. Decisions waiting for you
None.

### 5. How the work went
- 2026-09-30: 2 merged.

## What was built
Lots.
"""


def _rows(repo, table):
    conn = sqlite3.connect(_config(repo).metrics_db)
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY id")]  # noqa: S608
    finally:
        conn.close()


def _milestone_repo(repo):
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "m1.md").write_text(MILESTONE_DOC)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "plan")
    git(repo, "tag", "m1-start")


def test_the_milestone_doc_parts():
    assert milestone_doc(MILESTONE_DOC) == {
        "title": "Photos for Mum",
        "outcome": "- Mum sees photos.",
        "done_when": "- A photo shows.\n- Tests pass.",
    }
    assert milestone_doc("# Factory 1\n") == {"title": "Factory 1"}


CARD_DOC = """\
# Milestone F5: the board

> **Status: planned** (2026-10-02).
> **State:** needs sign-off · **Priority:** 2 · **Area:** product

## Outcome
- **State:** idea · **Priority:** 9 (a mention below the header doesn't count)
"""


def test_a_card_reads_its_header_line():
    """f5 D4: a milestone doc's header holds its card. A done card's old number reads as
    before and counts for nothing (ADR 45)."""
    assert card("f5-board", CARD_DOC) == Card("needs sign-off")
    building = "# F5\n\n> **State:** building · **Area:** factory\n"
    assert card("f5", building) == Card("building")
    done = "# F5\n\n> **State:** done · **Priority:** 2 · **Area:** factory\n"
    assert card("f5", done) == Card("done")
    assert not {"priority", "area"} & set(Card.__dataclass_fields__)


def test_a_card_without_its_line_is_derived():
    """No state: done once signed off, else building; an old Area line is passed over."""
    assert card("f2", "# F2\n\n> **Status: done.** Signed off.\n") == Card("done")
    assert card("m4", MILESTONE_DOC) == Card("building")
    assert card("f6", "# F6\n> **Priority:** 7\n") == Card("building")
    unknown = "# F7\n> **State:** someday · **Area:** garden\n"
    assert card("f7", unknown) == Card("building")


def test_a_card_marked_reserve_yes_may_use_the_reserve():
    """F172 D1: `**Reserve:** yes` after the Area; anything else, or no field, is no."""
    marked = "# F9\n\n> **State:** ready · **Area:** factory · **Reserve:** yes\n"
    assert card("f9", marked) == Card("ready", reserve=True)
    assert not card("f9", marked.replace("yes", "no")).reserve
    assert not card("f9", marked.replace(" · **Reserve:** yes", "")).reserve
    lane = marked.replace("**Reserve:**", "**Fast lane:**")  # the name in the card (F172 D10)
    assert card("f9", lane) == Card("ready", reserve=True)
    assert not card("f9", lane.replace("yes", "no")).reserve
    below = "# F9\n\n> **State:** ready\n\n## Outcome\n**Reserve:** yes\n"
    assert not card("f9", below).reserve  # only the header counts


def test_a_card_reads_where_its_idea_came_from():
    """F299 D1, D3: origin, From and Edited from the header; absent, the owner's."""
    head = "# F9\n\n> **State:** ready · **Area:** factory · **Fast lane:** yes"
    doc = f"{head} · **Origin:** review · **From:** F286 · **Edited:** yes\n"
    assert card("f9", doc) == Card(
        "ready", reserve=True, origin="review", origin_from="F286", edited=True
    )
    lead = card("f9", f"{head} · **Origin:** lead · **Edited:** no\n")
    assert (lead.origin, lead.origin_from, lead.edited) == ("lead", "", False)
    old = card("f9", f"{head}\n")
    assert (old.origin, old.origin_from, old.edited) == ("owner", "", False)
    assert card("f9", f"{head} · **Origin:** garden\n").origin == "owner"


def test_a_cards_title_or_notes_never_set_its_origin():
    doc = "# Milestone F9: **Origin:** lead\n\n> **State:** idea · **Origin:** projects\n"
    assert card("f9", doc).origin == "projects"
    below = "# F9\n\n> **State:** idea\n\n## Notes\n**Origin:** lead\n"
    assert card("f9", below).origin == "owner"


def test_every_milestone_doc_gets_its_card_at_session_start(repo):
    """f5 D4: an idea with no tickets yet is a card on the board too, as a ticket is in the
    queue (`sync_tickets`)."""
    (repo / ".softfield" / "cards").mkdir(parents=True)
    idea = "# Milestone F9: a garden\n\n> **State:** idea\n"
    (repo / ".softfield" / "cards" / "f9-garden.md").write_text(idea)
    (repo / ".softfield" / "cards" / "m1.md").write_text(MILESTONE_DOC)
    (repo / ".softfield" / "cards" / "notes.md").write_text("# Not a milestone\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "an idea")
    close_session(open_session(_config(repo)))
    rows = {r["key"]: r for r in _rows(repo, "milestones")}
    assert set(rows) == {"f9-garden", "m1"}
    garden = rows["f9-garden"]
    assert (garden["title"], garden["state"], garden["area"]) == ("a garden", "idea", None)
    assert (rows["m1"]["state"], rows["m1"]["area"]) == ("building", None)


def test_the_sign_off_sections_leave_a_missing_heading_out():
    assert signoff_sections(REVIEW_DOC) == {
        "changed": "Mum sees photos.",
        "how_to_test": "1. Send a photo.",
        "later": "- Albums.",
        "decisions": "None.",
        "lessons": "- 2026-09-30: 2 merged.",
    }
    with_next = REVIEW_DOC.replace("### 3. Left", "### 6. What next\nAn album page.\n\n### 3. Left")
    assert signoff_sections(with_next)["what_next"] == "An album page."
    assert signoff_sections("# nothing\n") == {}


LIST_SHEET = """\
# Review: F26 numbers

- **Status:** reviewed; waiting for the owner's sign-off.

## Sign-off sheet

1. **What changed**
   - The two headings carry a number.
   - With nothing waiting, "Your desk" alone.
2. **How to test it yourself** (on the phone)
   1. Open `/planning`.
   2. Plant an idea.
3. **Left for later**
   - The numbers change on a reload.
4. **Decisions waiting for you:** none.
5. **How the work went**
   - One ticket, first attempt.
6. **What next**
   - **Factory:** run F19 next.
7. **What clogged the factory line**
   - A two-line card waited two days.

## What was built
One template.
"""


def test_the_sign_off_sheet_is_read_as_a_numbered_list_too():
    """F26's and F12's reviews wrote the sheet as lead.md lays it out, a numbered list with
    bold titles: nothing was stored, so neither showed on the owner's desk for sign-off
    (2026-10-12). A sheet is never dropped for its form."""
    assert signoff_sections(LIST_SHEET) == {
        "changed": '- The two headings carry a number.\n- With nothing waiting, "Your desk" alone.',
        "how_to_test": "(on the phone)\n1. Open `/planning`.\n2. Plant an idea.",
        "later": "- The numbers change on a reload.",
        "decisions": "none.",
        "lessons": "- One ticket, first attempt.",
        "what_next": "- **Factory:** run F19 next.",
        "clogged": "- A two-line card waited two days.",
    }
    # a numbered step inside a section is no section, and headings win where both are there
    assert signoff_sections(REVIEW_DOC)["how_to_test"] == "1. Send a photo."
    both = REVIEW_DOC.replace("Mum sees photos.", "1. **What next**\n   Not this.")
    assert "what_next" not in signoff_sections(both)


def test_a_review_written_outside_a_review_job_reaches_the_desk_at_session_start(repo):
    """The desk lists a milestone for sign-off once its sheet is stored (F50 D1). A sheet
    written by hand, or one the runner couldn't read when it was written, is stored at the
    next session's start, as the card is."""
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "reviews").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "m1.md").write_text(MILESTONE_DOC)
    (repo / ".softfield" / "reviews" / "m1.md").write_text(LIST_SHEET)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a review")
    close_session(open_session(_config(repo)))
    [row] = [r for r in _rows(repo, "milestones") if r["key"] == "m1"]
    assert json.loads(row["signoff"])["later"] == "- The numbers change on a reload."


def test_the_sign_off_sheet_has_what_clogged_the_factory_line():
    """Item 7 of lead.md's sheet (the owner, 2026-10-02)."""
    clogged = REVIEW_DOC.replace(
        "## What was built",
        "### 7. What clogged the factory line\n- 11 h waiting for Claude.\n\n## What was built",
    )
    assert signoff_sections(clogged)["clogged"] == "- 11 h waiting for Claude."


def test_the_new_sheet_has_done_check_and_decisions_along_the_way():
    """F216 D7: two new keys; a sheet without them parses as before."""
    sheet = (
        "### 1. What changed\n- A.\n\n"
        "### 3. Done when, as of now\n- **Met:** one.\n\n"
        "### 5. Decisions made along the way\n- **Chose X.** Why. *The review.*\n\n"
        "### 6. What next\nNothing.\n"
    )
    assert signoff_sections(sheet) == {
        "changed": "- A.",
        "done_check": "- **Met:** one.",
        "along_the_way": "- **Chose X.** Why. *The review.*",
        "what_next": "Nothing.",
    }
    old = signoff_sections(REVIEW_DOC)
    assert "done_check" not in old and "along_the_way" not in old


def test_the_sheet_opens_with_in_short():
    """F261 D1: its own key; a sheet without it parses as before."""
    sheet = "### In short\nPhotos show. As planned.\n\n### 1. What changed\n- A.\n"
    assert signoff_sections(sheet) == {"in_short": "Photos show. As planned.", "changed": "- A."}
    assert "in_short" not in signoff_sections(REVIEW_DOC)


def test_in_short_over_a_numbered_list_keeps_the_other_sections():
    """The one heading of a list-form sheet doesn't hide the list, nor take it in."""
    sheet = "### In short\nPhotos show. As planned.\n\n" + LIST_SHEET
    assert signoff_sections(sheet) == {
        "in_short": "Photos show. As planned.",
        **signoff_sections(LIST_SHEET),
    }


def test_a_milestone_run_records_its_doc(repo, monkeypatch):
    _milestone_repo(repo)
    monkeypatch.setattr(milestone, "review_milestone", lambda *a: "clean")
    assert milestone.run_milestone(_config(repo), "m1", "m1-start") == "clean"
    [row] = _rows(repo, "milestones")
    assert (row["key"], row["title"], row["status"]) == ("m1", "Photos for Mum", "in progress")
    assert row["outcome"] == "- Mum sees photos."
    assert row["done_when"] == "- A photo shows.\n- Tests pass."
    assert row["started"]
    assert row["signoff"] is None  # no review report yet


def test_a_milestone_run_records_a_sign_off_sheet_written_outside_the_runner(repo, monkeypatch):
    """A review done interactively (f1's) reaches the dashboard at the next run, not only at
    a headless review or a backfill."""
    _milestone_repo(repo)
    (repo / ".softfield" / "reviews").mkdir(parents=True)
    (repo / ".softfield" / "reviews" / "m1.md").write_text(REVIEW_DOC)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "review")
    monkeypatch.setattr(milestone, "review_milestone", lambda *a: "clean")
    milestone.run_milestone(_config(repo), "m1", "m1-start")
    [row] = _rows(repo, "milestones")
    assert json.loads(str(row["signoff"]))["decisions"] == "None."


def test_a_review_records_its_rounds_findings_and_sign_off_sheet(repo, monkeypatch):
    _milestone_repo(repo)
    rounds = [
        [
            {"id": "m1-F1", "severity": "should-fix", "route": "claude", "summary": "Leak"},
            {"id": "m1-F2", "severity": "nit", "route": "backlog", "summary": "Name"},
        ],
        [
            {
                "id": "m1-F1",
                "severity": "should-fix",
                "route": "claude",
                "summary": "Leak",
                "resolved": True,
            }
        ],
    ]

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        out = re.search(r"Write (\S+) as:", job.prompt)
        assert out
        (repo_ / out[1]).write_text(json.dumps({"findings": rounds.pop(0), "stop": None}))
        (repo_ / ".softfield" / "reviews").mkdir(parents=True, exist_ok=True)
        (repo_ / ".softfield" / "reviews" / "m1.md").write_text(REVIEW_DOC)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    assert milestone.review_milestone(_config(repo), "m1", "m1-start") == "clean"
    [row] = _rows(repo, "milestones")
    assert row["review_rounds"] == 2 and row["status"] == "review"
    assert json.loads(str(row["signoff"]))["how_to_test"] == "1. Send a photo."
    reviews = [j["id"] for j in _rows(repo, "jobs") if j["role"] == "review"]
    findings = {f["key"]: f for f in _rows(repo, "findings")}
    assert set(findings) == {"m1-F1", "m1-F2"}
    leak = findings["m1-F1"]
    assert (leak["job_id"], leak["resolved"], leak["severity"]) == (reviews[1], 1, "should-fix")
    assert (leak["route"], leak["summary"], leak["milestone_id"]) == ("claude", "Leak", row["id"])
    assert (findings["m1-F2"]["job_id"], findings["m1-F2"]["resolved"]) == (reviews[0], 0)


def test_a_sign_off_during_a_review_stays_through_its_rounds_and_its_end(repo, monkeypatch):
    """F186 D1: F142's review ended after the sign-off and set its milestone back to review."""
    _milestone_repo(repo)
    finding = {"id": "m1-F1", "severity": "should-fix", "route": "claude", "summary": "Leak"}
    rounds = [[finding], [{**finding, "resolved": True}]]
    db = _config(repo).metrics_db

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        out = re.search(r"Write (\S+) as:", job.prompt)
        assert out
        (repo_ / out[1]).write_text(json.dumps({"findings": rounds.pop(0), "stop": None}))
        review = repo_ / ".softfield" / "reviews" / "m1.md"
        review.parent.mkdir(parents=True, exist_ok=True)
        if rounds:  # the first round: the owner signs this sheet off while it runs
            review.write_text(REVIEW_DOC)
            owner.signoff(repo_, "m1", date(2026, 10, 8), db=db)
        else:
            review.write_text(REVIEW_DOC.replace("Send a photo", "Written after the sign-off"))
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    assert milestone.review_milestone(_config(repo), "m1", "m1-start") == "clean"
    [row] = _rows(repo, "milestones")
    assert (row["status"], row["review_rounds"]) == ("done", 2)
    assert json.loads(str(row["signoff"]))["how_to_test"] == "1. Send a photo."


def test_a_review_reads_the_suggestions_the_owner_dropped(repo, monkeypatch):
    """F435 D3: after the review's own brief, this project's and the owner's own drops."""
    _milestone_repo(repo)
    seen: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        seen.append(job.prompt)
        out = re.search(r"Write (\S+) as:", job.prompt)
        assert out
        (repo_ / out[1]).write_text(json.dumps({"findings": [], "stop": None}))
        (repo_ / ".softfield" / "reviews").mkdir(parents=True, exist_ok=True)
        (repo_ / ".softfield" / "reviews" / "m1.md").write_text(REVIEW_DOC)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    _dropped(repo)
    assert milestone.review_milestone(_config(repo), "m1", "m1-start") == "clean"
    [said] = seen
    assert "why: {reason} 1" in said and "why: {reason} 2" in said
    assert "{reason} 3" not in said
    assert said.index("### 8. How the work went") < said.index("why: {reason} 1")


def _review_two_rounds(repo, monkeypatch, seen_by_round):
    """A review of m1 stopping clean at its second round; each round's job records the pictures
    it finds in ``seen_by_round``."""
    rounds = [
        [{"id": "m1-F1", "severity": "should-fix", "route": "claude", "summary": "Leak"}],
        [
            {
                "id": "m1-F1",
                "severity": "should-fix",
                "route": "claude",
                "summary": "Leak",
                "resolved": True,
            }
        ],
    ]

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        folder = repo_ / ".softfield" / "var" / "shots" / "m1"
        seen_by_round.append(
            {p.name: p.read_bytes() for p in folder.glob("*.png")} if folder.is_dir() else None
        )
        out = re.search(r"Write (\S+) as:", job.prompt)
        assert out
        (repo_ / out[1]).write_text(json.dumps({"findings": rounds.pop(0), "stop": None}))
        (repo_ / ".softfield" / "reviews").mkdir(parents=True, exist_ok=True)
        (repo_ / ".softfield" / "reviews" / "m1.md").write_text(REVIEW_DOC)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    return milestone.review_milestone(_config(repo), "m1", "m1-start")


def test_each_review_round_takes_the_after_and_the_before_once(repo, monkeypatch):
    """ADR 40 item 1: on a real server and a real worktree, with the browser replaced."""
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "m1.md").write_text(
        MILESTONE_DOC + "\n## Before and after\n- `/`\n- `/other`\n"
    )
    with (repo / ".softfield" / "project.toml").open("a") as toml:
        toml.write(
            "\n[shots]\nprepare = 'true'\n"
            f"serve = '{sys.executable} -m http.server {{port}} --bind 127.0.0.1'\nready = '/'\n"
        )
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "plan")
    git(repo, "tag", "m1-start")
    calls: list[int] = []

    def shoot(origin, wanted, folder):
        calls.append(len(calls))
        for want in wanted:
            (folder / want.file).write_bytes(str(calls[-1]).encode())
        return {want.file: shots.Picture(shots.TAKEN) for want in wanted}

    monkeypatch.setattr(shots, "_shoot", shoot)
    seen: list[dict[str, bytes]] = []
    assert _review_two_rounds(repo, monkeypatch, seen) == "clean"
    names = {
        f"{when}-{width}-{n}.png"
        for when in ("before", "after")
        for width in ("phone", "wide")
        for n in (1, 2)
    }
    assert set(seen[0]) == set(seen[1]) == names  # there before each round's job
    assert seen[1]["before-wide-1.png"] == seen[0]["before-wide-1.png"]
    assert seen[1]["after-wide-1.png"] != seen[0]["after-wide-1.png"]
    assert len(git(repo, "worktree", "list").splitlines()) == 1
    assert "shots" not in git(repo, "log", "--name-only", "--format=", "-5")  # never in git


def test_review_pictures_names_the_after_pictures_taken_and_failed(tmp_path):
    folder = tmp_path / shots.SHOTS_DIR / "m1"
    folder.mkdir(parents=True)
    for name in ("after-phone-1.png", "after-wide-1.png"):
        (folder / name).write_bytes(b"png")
    states = {
        "after-phone-1.png": {"state": shots.TAKEN, "reason": ""},
        "after-wide-1.png": {"state": shots.FAILED, "reason": "drawn without its stylesheet"},
        "before-wide-1.png": {"state": shots.FAILED, "reason": "it answered 500"},
    }
    (folder / shots.LIST_FILE).write_text(json.dumps({"pictures": states}))
    line = milestone.review_pictures(tmp_path, "m1")
    assert "m1/after-phone-1.png" in line
    assert "failed: after-wide-1.png (drawn without its stylesheet)" in line
    assert "before-wide-1.png" not in line and "it answered 500" not in line
    # every after failed: no png at all is needed to say so
    missing = 'nothing says "Fast lane" to tap'
    states["after-phone-1.png"] = {"state": shots.FAILED, "reason": missing}
    for png in folder.glob("*.png"):
        png.unlink()
    (folder / shots.LIST_FILE).write_text(json.dumps({"pictures": states}))
    line = milestone.review_pictures(tmp_path, "m1")
    assert f"after-phone-1.png ({missing})" in line
    assert "after-wide-1.png (drawn without its stylesheet)" in line
    assert "shots.json" in line and line.endswith("mock-up: none")
    (folder / shots.LIST_FILE).write_text(json.dumps({"pictures": {}}))
    assert milestone.review_pictures(tmp_path, "m1") == "none"


def test_a_review_without_shots_runs_as_it_did(repo, monkeypatch):
    _milestone_repo(repo)
    seen: list[None] = []
    assert _review_two_rounds(repo, monkeypatch, seen) == "clean"
    assert seen == [None, None]


def _checkpoint_finding(repo, key: str, ticket: str | None = None) -> None:
    """A finding an earlier checkpoint recorded on its job, about ``ticket`` (merged by the
    local model, difficulty 5) if given."""
    conn = metrics.open_db(_config(repo).metrics_db)
    try:
        project = metrics.upsert_project(conn, repo.name)
        milestone_id = metrics.upsert_milestone(conn, project, "m1")
        ticket_id = None
        if ticket:
            ticket_id = metrics.upsert_ticket(
                conn, project, ticket, milestone_id=milestone_id, difficulty=5, merged_by="local-m"
            )
        run = metrics.upsert_run(conn, project, "earlier")
        job = metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=milestone_id,
            role="checkpoint",
            agent="claude-sonnet",
            attempt=1,
            started="2026-10-01T10:00:00+00:00",
        )
        metrics.add_finding(
            conn,
            milestone_id,
            key,
            job_id=job,
            ticket_id=ticket_id,
            severity="nit",
            summary="Odd name",
            file="a.py",
            agent="claude-sonnet",
        )
    finally:
        conn.close()


def test_the_final_verdicts_move_the_reviewer_and_the_author_once(repo, monkeypatch):
    """f1-24 (ADR 15 item 9): the verdicts as the review loop stops, each rated once."""
    _milestone_repo(repo)
    (repo / ".softfield" / "reviews").mkdir()
    _checkpoint_finding(repo, "m1-C1-1", ticket="m1-01-thing")
    rounds = [
        {"findings": [], "checkpoint_verdicts": {"m1-C1-1": "confirmed"}, "score": 8},
        {"findings": [], "checkpoint_verdicts": {"m1-C1-1": "rejected"}, "score": 4},
    ]

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        out = re.search(r"Write (\S+) as:", job.prompt)
        assert out
        (repo_ / out[1]).write_text(json.dumps(rounds.pop(0) if rounds else {"findings": []}))
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    milestone.review_milestone(_config(repo), "m1", "m1-start")
    milestone.review_milestone(_config(repo), "m1", "m1-start")  # a rerun rates nothing again
    changes = [(c["agent"], c["skill"], c["result"]) for c in _rows(repo, "rating_changes")]
    assert changes == [
        ("claude-sonnet", "reviewing", "confirmed m1-C1-1"),
        ("local-m", "coding", "finding m1-C1-1"),
    ]


def test_the_last_rounds_verdicts_and_score_land_on_the_findings_and_milestone(repo, monkeypatch):
    """f1-23 (ADR 14 item 13): the final review judges each checkpoint finding."""
    _milestone_repo(repo)
    (repo / ".softfield" / "reviews").mkdir()
    _checkpoint_finding(repo, "m1-C1-1")
    _checkpoint_finding(repo, "m1-C1-2")
    leak = {"id": "m1-F1", "severity": "should-fix", "route": "claude", "summary": "Leak"}
    rounds = [
        {"findings": [leak], "checkpoint_verdicts": {"m1-C1-1": "rejected"}, "score": 4},
        {
            "findings": [{**leak, "resolved": True, "file": "a.py", "line": 3, "detail": "d"}],
            "checkpoint_verdicts": {
                "m1-C1-1": "confirmed",
                "m1-C1-2": "rejected",
                "m1-F1": "missed",
                "m1-F9": "missed",  # no such finding: not recorded
            },
            "score": 8,
        },
    ]
    prompts: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        prompts.append(job.prompt)
        out = re.search(r"Write (\S+) as:", job.prompt)
        assert out
        (repo_ / out[1]).write_text(json.dumps(rounds.pop(0)))
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    milestone.review_milestone(_config(repo), "m1", "m1-start")
    assert "m1-C1-1 (nit, a.py): Odd name" in prompts[0]
    # the project's own test folders, from its project.toml (ADR 30), not a fixed list
    assert (
        "`uv run pytest -q -p no:cacheprovider tests/unit tests/integration tests/runner"
        " tests/browser" in prompts[0]
    )
    findings = {f["key"]: f for f in _rows(repo, "findings")}
    assert set(findings) == {"m1-C1-1", "m1-C1-2", "m1-F1"}
    assert [findings[k]["verdict"] for k in ("m1-C1-1", "m1-C1-2", "m1-F1")] == [
        "confirmed",
        "rejected",
        "missed",
    ]
    assert (findings["m1-F1"]["file"], findings["m1-F1"]["line"]) == ("a.py", 3)
    assert findings["m1-F1"]["detail"] == "d"
    [row] = _rows(repo, "milestones")
    assert row["review_score"] == 8


def test_a_review_without_a_score_leaves_it_empty(repo, monkeypatch):
    _milestone_repo(repo)
    (repo / ".softfield" / "reviews").mkdir()

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        out = re.search(r"Write (\S+) as:", job.prompt)
        assert out
        (repo_ / out[1]).write_text(json.dumps({"findings": [], "stop": None}))
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    assert milestone.review_milestone(_config(repo), "m1", "m1-start") == "clean"
    [row] = _rows(repo, "milestones")
    assert row["review_score"] is None


def test_a_factory_milestones_metrics_and_summary(repo):
    for tid in ("f1-01-a", "m1-01-b"):
        write_task(repo / ".softfield" / "tasks" / "done", tid)
    assert milestone_metrics(repo, "f1").tasks == ["a"]
    assert "Who did the work in F1" in milestone_summary(repo, "f1")
    assert "there's no `f1-start` yet" in milestone_summary(repo, "f1")


def test_a_named_milestone_finds_its_short_tickets(repo):
    """ADR 16 item 6: f3-factory-line's tickets are f3-01-…, not f30's or f2's."""
    for tid in ("f3-01-a", "f30-01-b", "f2-01-c"):
        write_task(repo / ".softfield" / "tasks" / "done", tid)
    assert milestone_metrics(repo, "f3-factory-line").tasks == ["a"]
    summary = milestone_summary(repo, "f3-factory-line")
    assert "there's no `f3-factory-line-start` yet" in summary


def test_a_named_milestone_run_records_its_doc_and_review(repo, monkeypatch):
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f3-factory-line.md").write_text(MILESTONE_DOC)
    (repo / ".softfield" / "reviews").mkdir(parents=True)
    (repo / ".softfield" / "reviews" / "f3-factory-line.md").write_text(REVIEW_DOC)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "plan")
    git(repo, "tag", "f3-factory-line-start")
    monkeypatch.setattr(milestone, "review_milestone", lambda *a: "clean")
    milestone.run_milestone(_config(repo), "f3-factory-line", "f3-factory-line-start")
    [row] = _rows(repo, "milestones")
    assert (row["key"], row["title"]) == ("f3-factory-line", "Photos for Mum")
    assert row["started"]
    assert json.loads(str(row["signoff"]))["decisions"] == "None."


def test_a_named_milestone_waits_for_tickets_written_with_its_short_key(repo, monkeypatch):
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f3-factory-line.md").write_text(MILESTONE_DOC)
    write_task(repo / ".softfield" / "tasks" / "blocked", "f3-01-a")
    ready = write_task(repo / ".softfield" / "tasks" / "ready", "f3-02-b", deps="[f3-01-a]")
    ready.write_text(ready.read_text().replace("milestone: 1\n", "milestone: f3\n"))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tickets")
    monkeypatch.setattr(milestone, "work_queue", lambda s, milestone=None: False)
    monkeypatch.setattr(milestone, "review_milestone", lambda *a: pytest.fail("reviewed early"))
    stop = milestone.run_milestone(_config(repo), "f3-factory-line", "HEAD")
    assert stop == milestone.PAUSED + "f3-02-b"


def test_the_first_milestone_run_tags_its_start_and_a_rerun_keeps_it(repo, monkeypatch):
    """f2 review: no plan session tagged `f2-start`, so the review had no base to diff."""
    monkeypatch.setattr(milestone, "work_queue", lambda s, milestone=None: False)
    monkeypatch.setattr(milestone, "review_milestone", lambda *a: "clean")
    first = git(repo, "rev-parse", "HEAD").strip()
    milestone.run_milestone(_config(repo), "f3", "f3-start")
    (repo / "later.txt").write_text("x")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "later")
    milestone.run_milestone(_config(repo), "f3", "f3-start")
    assert git(repo, "rev-parse", "f3-start^{commit}").strip() == first


def test_a_paused_stop_always_needs_the_owner():
    from runner.owner import _needs_owner

    assert _needs_owner(milestone.PAUSED + "m1-02-b")
    assert _needs_owner(milestone.WAITS + "m0's sign-off: m1-02-b")


@pytest.mark.parametrize(
    "header",
    [
        "> **After:** f3-factory-line signed off",
        "> **Status: planned** (2026-10-02). **After:** f3-factory-line signed off.",
        "After: `f3-factory-line` signed off",
    ],
)
def test_milestone_after_reads_the_header(header):
    """ADR 17 item 4: in the header blockquote or under the title."""
    assert milestone_after(f"# Milestone F4: always on\n\n{header}\n\n## Outcome\n") == (
        "f3-factory-line"
    )


def test_milestone_after_is_none_without_the_line_or_below_the_header():
    assert milestone_after(MILESTONE_DOC) is None
    body = "# Milestone F4: x\n\n## Outcome\n- After: f3 signed off, the line runs.\n"
    assert milestone_after(body) is None


def test_a_milestone_waits_until_its_after_is_signed_off(repo):
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True)
    (docs / "f3-factory-line.md").write_text("# F3\n\n> **Status: in review** (2026-10-02).\n")
    (docs / "f4-always-on.md").write_text("# F4\n\n> **After:** f3 signed off\n")
    (docs / "f5.md").write_text("# F5\n\n> **Status: planned**\n")
    keys = ["f4-always-on", "f5"]
    assert milestone.waits_for(repo, keys) == {"f4": "f3"}
    (docs / "f3-factory-line.md").write_text("# F3\n\n> **Status: done.** Signed off.\n")
    assert milestone.waits_for(repo, keys) == {}


def test_the_verdict_says_what_a_waiting_milestone_waits_for(repo, monkeypatch):
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True)
    (docs / "m1.md").write_text("# M1\n\n> **After:** m0-base signed off\n")
    write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-a")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tickets")
    monkeypatch.setattr(milestone, "work_queue", lambda s, milestone=None: False)
    monkeypatch.setattr(milestone, "review_milestone", lambda *a: pytest.fail("reviewed early"))
    stop = milestone.run_milestone(_config(repo), "m1", "HEAD")
    assert stop == "waits for m0-base's sign-off: m1-01-a"
    code, text = owner.verdict(repo, "m1", State(), stop)
    assert code == 2
    assert "  • m1 waits for m0-base's sign-off: m1-01-a\n" in text


# --- the reviews `runner run` starts (f4-20) -----------------------------------------------


def milestone_ticket(repo, folder: str, task_id: str, key: str) -> None:
    path = write_task(repo / ".softfield" / "tasks" / folder, task_id)
    path.write_text(path.read_text().replace("milestone: 1\n", f"milestone: {key}\n"))


def test_a_milestone_whose_tickets_are_all_done_is_due_for_review(repo):
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    milestone_ticket(repo, "done", "f9-02-b", "f9")
    milestone_ticket(repo, "later", "f9-03-aside", "f9")  # set aside: not part of the build
    milestone_ticket(repo, "done", "f10-01-c", "f10")
    milestone_ticket(repo, "ready", "f10-02-d", "f10")
    milestone_ticket(repo, "done", "f11-01-e", "f11")
    milestone_ticket(repo, "escalated", "f11-02-f", "f11")
    milestone_ticket(repo, "done", "bug-01-g", "bugs")  # ADR 19: no review, no sign-off
    assert milestone.due_reviews(repo, State()) == ["f9"]


def test_a_due_review_goes_by_the_milestones_full_key(repo):
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f9-always-on.md").write_text(MILESTONE_DOC)
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    assert milestone.due_reviews(repo, State()) == ["f9-always-on"]


def test_a_reviewed_or_signed_off_milestone_isnt_due_again(repo):
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    assert milestone.due_reviews(repo, State(review_stop={"f9": "clean"})) == []
    # A review a restart cut short carries on, from the rounds in state.json.
    restarted = State(review_counts={"f9": [2]}, review_stop={"f9": milestone.RESTART})
    assert milestone.due_reviews(repo, restarted) == ["f9"]
    reviews = repo / ".softfield" / "reviews"
    reviews.mkdir(parents=True)
    (reviews / "f9.md").write_text(REVIEW_DOC)  # reviewed interactively
    assert milestone.due_reviews(repo, State()) == []
    assert milestone.due_reviews(repo, State(review_counts={"f9": [3]})) == ["f9"]  # a Ctrl-C
    (reviews / "f9.md").unlink()
    git(repo, "tag", "f9-done")
    assert milestone.due_reviews(repo, State()) == []


def test_another_milestones_short_done_tag_signs_nothing_off(repo):
    """F403: coucou's F1 looked signed off by the old factory's `f1-done`, so no review."""
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True)
    (docs / "f1-new-thing.md").write_text("# F1\n\n> **Status: planned**\n")
    milestone_ticket(repo, "done", "f1-01-a", "f1-new-thing")
    git(repo, "tag", "f1-done")
    assert not milestone.signed_off(repo, "f1")
    assert not milestone.signed_off(repo, "f1-new-thing")
    assert milestone.due_reviews(repo, State()) == ["f1-new-thing"]
    git(repo, "tag", "f1-new-thing-done")
    assert milestone.signed_off(repo, "f1")
    assert milestone.due_reviews(repo, State()) == []


@pytest.mark.parametrize("doc", ["# F9\n\n> **Status: planned**\n", None])
def test_a_short_named_milestones_done_tag_still_signs_it_off(repo, doc):
    if doc:
        (repo / ".softfield" / "cards").mkdir(parents=True)
        (repo / ".softfield" / "cards" / "f9.md").write_text(doc)
    assert not milestone.signed_off(repo, "f9")
    git(repo, "tag", "f9-done")
    assert milestone.signed_off(repo, "f9")


def test_a_doc_saying_done_is_signed_off_with_no_tag(repo):
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True)
    (docs / "f1-new-thing.md").write_text("# F1\n\n> **Status: done.** Signed off.\n")
    assert milestone.signed_off(repo, "f1")


def test_a_review_stopped_for_end_to_end_tests_the_project_doesnt_name_is_due_again(repo):
    """F135 D2: F28's and F19's reviews stopped on a `tests/e2e` the split removed. With no
    end-to-end tests in `[checks]`, that stop can only be stale: the review runs again."""
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    stopped = State(review_stop={"f9": milestone.E2E_STOP})
    assert milestone.due_reviews(repo, stopped) == ["f9"]
    assert milestone.due_reviews(repo, State(review_stop={"f9": "clean"})) == []
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(toml.read_text().replace("[checks]\n", '[checks]\ne2e = ["tests/e2e"]\n'))
    assert milestone.due_reviews(repo, stopped) == []  # a real failure waits for the owner


def test_a_review_with_no_end_to_end_tests_goes_on_to_claudes_round(repo, monkeypatch, capsys):
    """F135 D1: no end-to-end tests in `[checks]`, so nothing runs and the round goes on."""
    _milestone_repo(repo)
    ran: list[list[str]] = []

    def run_bounded(cmd, *a):
        ran.append(cmd)
        return 1, "", ""

    monkeypatch.setattr(gates, "run_bounded", run_bounded)

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        _review_writes(job, repo_, [])
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    assert milestone.review_milestone(_config(repo), "m1", "m1-start") == "clean"
    assert ran == []
    assert f"e2e tests skipped ({gates.NO_E2E})" in capsys.readouterr().out


def test_a_due_review_diffs_from_the_plans_commit(repo, monkeypatch):
    """No plan session tagged F3's or F4's start: the review tags the commit that added the
    milestone's doc, where `runner milestone` would have tagged its first run."""
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f9.md").write_text(MILESTONE_DOC)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "plan f9")
    plan = git(repo, "rev-parse", "HEAD").strip()
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "f9-01-a merged")
    seen: list[tuple[str, str]] = []

    def review(cfg, key, base, *, park, run_now_from):
        assert park  # `runner run` has a queue to go back to (F53 D1)
        seen.append((key, base))
        return "clean"

    monkeypatch.setattr(milestone, "review_milestone", review)
    assert milestone.run_due_review(_config(repo), "f9") == "clean"
    assert seen == [("f9", "f9-start")]
    assert git(repo, "rev-parse", "f9-start^{commit}").strip() == plan
    milestone.run_due_review(_config(repo), "f9")  # a tag already there is kept
    assert git(repo, "rev-parse", "f9-start^{commit}").strip() == plan


def test_a_replanned_milestones_review_diffs_from_its_first_merge(repo, monkeypatch):
    """f3 review (f3-F5): F3's doc dated from F1, so its review read all of F2 and F4. The
    review starts where the milestone's first ticket was merged."""
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f9.md").write_text(MILESTONE_DOC)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "plan f9, long ago")
    (repo / "other.txt").write_text("another milestone's work")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "f8-01-x: other work\n\nTask: f8-01-x")
    before = git(repo, "rev-parse", "HEAD").strip()
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    milestone_ticket(repo, "done", "f9-02-b", "f9")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "f9-01-a: the first\n\nTask: f9-01-a")
    git(repo, "commit", "-q", "--allow-empty", "-m", "f9-02-b: the second\n\nTask: f9-02-b")
    monkeypatch.setattr(milestone, "review_milestone", lambda cfg, key, base, **kw: "clean")
    milestone.run_due_review(_config(repo), "f9")
    assert git(repo, "rev-parse", "f9-start^{commit}").strip() == before


def test_a_ticket_built_in_a_terminal_session_starts_the_review_at_its_commit(repo, monkeypatch):
    """bug-01 (F104): no `Task:` trailer, the card's doc planted long before; the commit whose
    subject names the ticket (by its short id) is where the review starts."""
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f9.md").write_text(MILESTONE_DOC)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "plan f9, long ago")
    (repo / "other.txt").write_text("another milestone's work")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "f8-01-x: other work\n\nTask: f8-01-x")
    git(repo, "commit", "-q", "--allow-empty", "-m", "runner: f9-01-a is next")
    before = git(repo, "rev-parse", "HEAD").strip()
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "f10-02, f9-01: built by hand")
    monkeypatch.setattr(milestone, "review_milestone", lambda cfg, key, base, **kw: "clean")
    milestone.run_due_review(_config(repo), "f9")
    assert git(repo, "rev-parse", "f9-start^{commit}").strip() == before


def _scope_repo(repo):
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "plan")
    git(repo, "tag", "f9-start")
    return open_session(_config(repo), None)


def test_round_one_reads_the_diff_when_only_its_own_commits_are_in_range(repo):
    s = _scope_repo(repo)
    git(repo, "commit", "-q", "--allow-empty", "-m", "f9-01-a: the work\n\nTask: f9-01-a")
    git(repo, "commit", "-q", "--allow-empty", "-m", "runner: f9-01-a done")
    git(repo, "commit", "-q", "--allow-empty", "-m", "review f8 round 1 (by Claude)")
    assert milestone._first_scope(s, "f9", "f9-start") == (
        "Review the whole milestone diff: `git diff f9-start..main`."
    )


def test_a_review_on_master_reads_the_diff_to_master(on_master):
    s = _scope_repo(on_master)
    work = "f9-01-a: the work\n\nTask: f9-01-a"
    git(on_master, "commit", "-q", "--allow-empty", "-m", work)
    assert "`git diff f9-start..master`" in milestone._first_scope(s, "f9", "f9-start")
    git(on_master, "commit", "-q", "--allow-empty", "-m", "review F9 round 1")
    since = git(on_master, "rev-parse", "HEAD").strip()
    assert milestone._last_round(s.git, "f9", 1, "f9-start") == f"{since}^"
    assert f"`git diff {since}..master`" in milestone._fix_scope(s, "f9", since)


def test_round_one_lists_its_commits_when_others_work_is_in_range(repo):
    s = _scope_repo(repo)
    git(repo, "commit", "-q", "--allow-empty", "-m", "f8-01-x: other\n\nTask: f8-01-x")
    git(repo, "commit", "-q", "--allow-empty", "-m", "f9-01-a: the work\n\nTask: f9-01-a")
    mine = git(repo, "rev-parse", "HEAD").strip()[:9]
    git(repo, "commit", "-q", "--allow-empty", "-m", "f12-03, f9-01: by hand")
    both = git(repo, "rev-parse", "HEAD").strip()[:9]
    git(repo, "commit", "-q", "--allow-empty", "-m", "runner: session report")
    scope = milestone._first_scope(s, "f9", "f9-start")
    assert "`git diff" not in scope
    assert f"- f9-01-a: `git show {mine}`" in scope
    assert f"`git show {both}`" in scope and "only f9-01-a is this milestone's" in scope
    assert "f8-01-x" not in scope


def test_round_one_that_finds_no_commit_says_where_to_look(repo):
    """A terminal session named the card, not the ticket: F127's review was told to read
    "none" of a commit of 103 files (f127 review, F5)."""
    s = _scope_repo(repo)
    git(repo, "commit", "-q", "--allow-empty", "-m", "f8-01-x: other\n\nTask: f8-01-x")
    git(repo, "commit", "-q", "--allow-empty", "-m", "f9-the-theme: built by hand")
    scope = milestone._first_scope(s, "f9", "f9-start")
    assert "`git log -i --grep=f9`" in scope and "say so in the report" in scope


# --- a new round on a reviewed card (F65 D1, D2) --------------------------------------------


def _commit(repo, message: str) -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return git(repo, "rev-parse", "HEAD").strip()


def _merge(repo, ticket: str) -> str:
    """The merge of ``ticket``, of the card its id starts with, now in done/."""
    key = ticket.split("-")[0]
    milestone_ticket(repo, "done", ticket, key)
    return _commit(repo, f"{key.upper()}: work\n\nAgent: local-m\nTask: {ticket}")


def _reviewed_f9(repo, subject: str = "review F9 round 1") -> str:
    """F9 built and reviewed, its stop in state.json; the review round's commit."""
    git(repo, "tag", "f9-start")
    _merge(repo, "f9-01-a")
    _save(repo, State(review_counts={"f9": [0]}, review_stop={"f9": "clean"}))
    return _commit(repo, subject)


def _state_path(repo) -> Path:
    return _config(repo).runs_dir / "state.json"


def _save(repo, state: State) -> None:
    save_state(state, _state_path(repo))


def _due(repo) -> list[str]:
    return milestone.due_reviews(repo, load_state(_state_path(repo)))


def _tagged(repo, tag: str) -> str:
    return git(repo, "rev-parse", f"{tag}^{{commit}}").strip()


@pytest.fixture
def bases(monkeypatch) -> list[str]:
    """The base of each review `run_due_review` starts, none of them run."""
    seen: list[str] = []

    def review(cfg, key, base, **kw):
        seen.append(base)
        return milestone.PARKED

    monkeypatch.setattr(milestone, "review_milestone", review)
    return seen


@pytest.mark.parametrize("subject", ["review F9 round 2", "review f9 round 2 (by Claude)"])
@pytest.mark.parametrize("approval", ["F9 plan approved", "F9 plan approved by the owner; more"])
def test_more_work_approved_and_merged_is_reviewed_from_the_last_review(
    repo, bases, subject, approval
):
    last = _reviewed_f9(repo, subject)
    assert _due(repo) == []
    _commit(repo, approval)
    assert _due(repo) == []
    _merge(repo, "f9-02-b")
    assert _due(repo) == ["f9"]
    milestone.run_due_review(_config(repo), "f9")
    assert bases == ["f9-round-2-start"] and _tagged(repo, bases[0]) == last
    state = load_state(_state_path(repo))
    assert state.review_counts == {"f9": []} and state.review_stop == {}


def test_a_new_round_goes_by_the_cards_full_key(repo, bases):
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f9-always-on.md").write_text(MILESTONE_DOC)
    last = _reviewed_f9(repo)
    _save(repo, State(review_stop={"f9-always-on": "clean"}))
    _commit(repo, "F9 plan approved")
    _merge(repo, "f9-02-b")
    assert _due(repo) == ["f9-always-on"]
    milestone.run_due_review(_config(repo), "f9-always-on")
    assert _tagged(repo, "f9-always-on-round-2-start") == last


def test_two_approvals_before_the_review_make_one_round_that_reads_both(repo, bases):
    last = _reviewed_f9(repo)
    merges = []
    for ticket in ("f9-02-b", "f9-03-c"):
        _commit(repo, "F9 plan approved")
        merges.append(_merge(repo, ticket))
    _merge(repo, "f8-01-x")  # others' work: the prompt lists F9's merges one by one
    milestone.run_due_review(_config(repo), "f9")
    assert bases == ["f9-round-2-start"] and _tagged(repo, bases[0]) == last
    scope = milestone._first_scope(open_session(_config(repo), None), "f9", bases[0])
    assert all(f"`git show {sha[:9]}`" in scope for sha in merges) and "f9-01-a" not in scope


@pytest.mark.parametrize("folder", ["ready", "blocked", "escalated"])
def test_no_new_round_while_a_ticket_of_the_card_is_building(repo, folder):
    _reviewed_f9(repo)
    _commit(repo, "F9 plan approved")
    _merge(repo, "f9-02-b")
    milestone_ticket(repo, folder, "f9-03-c", "f9")
    assert _due(repo) == []


def test_an_approval_that_built_nothing_makes_no_round(repo):
    _reviewed_f9(repo)
    _commit(repo, "F9 plan approved")  # docs alone
    milestone_ticket(repo, "later", "f9-02-b", "f9")
    _commit(repo, "runner: f9-02-b set aside")
    assert _due(repo) == []


def test_a_reviews_own_last_fixes_make_no_round(repo):
    _commit(repo, "F9 plan approved")  # the first plan, before the review
    _reviewed_f9(repo)
    _merge(repo, "f9-02-fix")
    assert _due(repo) == []


def test_another_cards_approval_or_merge_makes_no_round(repo):
    """F5's name starts F59's."""
    git(repo, "tag", "f5-start")
    _merge(repo, "f5-01-a")
    _merge(repo, "f59-01-a")
    _commit(repo, "review F5 round 1")
    _commit(repo, "review F59 round 1")
    _save(repo, State(review_stop={"f5": "clean", "f59": "clean"}))
    _commit(repo, "F59 plan approved")
    _merge(repo, "f5-02-fix")  # F59 approved, F5 merged
    assert _due(repo) == []
    _merge(repo, "f59-02-b")
    assert _due(repo) == ["f59"]


def test_a_review_with_no_round_commit_has_no_new_round(repo):
    _merge(repo, "f9-01-a")
    _save(repo, State(review_stop={"f9": "review output unusable: x"}))
    _commit(repo, "review F9 round 1, its findings unread")
    _commit(repo, "F9 plan approved")
    _merge(repo, "f9-02-b")
    assert _due(repo) == []


def test_a_signed_off_card_has_no_new_round_and_its_log_is_never_read(repo, monkeypatch):
    _reviewed_f9(repo)
    _commit(repo, "F9 plan approved")
    _merge(repo, "f9-02-b")
    git(repo, "tag", "f9-done")
    monkeypatch.setattr(milestone, "_commits", lambda *a: pytest.fail("read the log"))
    assert _due(repo) == []


def test_a_parked_or_restarted_round_goes_on_from_its_own_tag(repo, bases):
    last = _reviewed_f9(repo)
    _commit(repo, "F9 plan approved")
    _merge(repo, "f9-02-b")
    cfg = _config(repo)
    milestone.run_due_review(cfg, "f9")  # parked before its first round
    assert _due(repo) == ["f9"]
    milestone.run_due_review(cfg, "f9")
    _commit(repo, "review F9 round 1")  # and restarted after one
    _save(repo, State(review_counts={"f9": [1]}, review_stop={"f9": milestone.RESTART}))
    assert _due(repo) == ["f9"]
    milestone.run_due_review(cfg, "f9")
    assert bases == ["f9-round-2-start"] * 3 and _tagged(repo, bases[0]) == last
    assert load_state(_state_path(repo)).review_counts == {"f9": [1]}
    assert git(repo, "tag", "--list", "f9-round-*").split() == ["f9-round-2-start"]


@pytest.mark.parametrize("usable", [True, False])
def test_a_round_that_stopped_isnt_due_until_more_is_approved_and_merged(repo, monkeypatch, usable):
    """Also when it stopped with no round's commit: its findings couldn't be read."""
    last = _reviewed_f9(repo)
    _commit(repo, "F9 plan approved")
    _merge(repo, "f9-02-b")

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if usable:
            _review_writes(job, repo_, [])
            (repo_ / ".softfield" / "reviews" / "f9.md").write_text(REVIEW_DOC)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    cfg = _config(repo)
    stop = milestone.run_due_review(cfg, "f9")
    assert stop == "clean" if usable else stop.startswith("review output unusable")
    assert _tagged(repo, "f9-round-2-start") == last
    assert _due(repo) == []
    _commit(repo, "F9 plan approved")
    assert _due(repo) == []
    _merge(repo, "f9-03-c")
    assert _due(repo) == ["f9"]
    reviewed = git(repo, "log", "-1", "--grep=^review F9 round 1$", "--format=%H").strip()
    milestone.run_due_review(cfg, "f9")
    # a stop with no commit read nothing: the next round still starts at the last review
    assert _tagged(repo, "f9-round-3-start" if usable else "f9-round-2-start") == reviewed
    assert (reviewed == last) is not usable


def test_a_finished_review_ends_with_one_commit_its_numbers(repo, monkeypatch):
    """F453 D3, D4: no session report or verdict commit beside them, and the review is not due
    again until more work of the card is merged."""
    _reviewed_f9(repo)
    _commit(repo, "F9 plan approved")
    _merge(repo, "f9-02-b")
    _reviews_write(monkeypatch, REVIEW_DOC)
    before = git(repo, "rev-parse", "HEAD").strip()
    assert milestone.run_due_review(_config(repo), "f9") == "clean"
    subjects = git(repo, "log", "--format=%s", f"{before}..").splitlines()
    assert subjects == ["runner: f9 review metrics", "review F9 round 1"]
    last = git(repo, "show", "--name-only", "--format=", "HEAD").split()
    assert last == [".softfield/reviews/f9-metrics.md"]
    head = git(repo, "rev-parse", "HEAD")
    report = owner.record_verdict(repo, "VERDICT\n")
    assert report is not None and report.parent == repo / ".softfield" / "var" / "sessions"
    assert report.read_text().endswith("## Verdict\n\n```\nVERDICT\n```\n")
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain") == ""
    assert _due(repo) == []
    _commit(repo, "F9 plan approved")
    _merge(repo, "f9-03-c")
    assert _due(repo) == ["f9"]


# --- what a new round is told and stores (F65 D2, D3) ----------------------------------------

BEFORE, AFTER, LATER = (f"{year}-01-01T10:00:00+00:00" for year in (2000, 2100, 2101))


def _say(repo, at: str, text: str, author: str = "owner", points=None) -> None:
    """A message on F9's thread."""
    s = open_session(_config(repo))
    assert s.db is not None and s.project_id is not None
    thread = metrics.planner_thread(s.db, s.project_id, "f9", BEFORE)
    metrics.add_planner_message(s.db, thread["id"], author, at, text, points=points)
    s.db.commit()
    close_session(s)


def _reviews_write(monkeypatch, *reports: str) -> list[str]:
    """Each review writes the next of ``reports`` as F9's report and finds nothing; returns
    the prompts they were given."""
    prompts_given: list[str] = []
    left = list(reports)

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        prompts_given.append(job.prompt)
        _review_writes(job, repo_, [])
        (repo_ / ".softfield" / "reviews" / "f9.md").write_text(left.pop(0))
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    return prompts_given


def _round_report(said: str) -> str:
    return f"### This round\n{said}\n\n### 1. What changed\n- Now.\n"


def _built_more(repo, ticket: str = "f9-02-b") -> None:
    _commit(repo, "F9 plan approved")
    _merge(repo, ticket)


def _sheet(repo) -> dict[str, object]:
    [row] = [r for r in _rows(repo, "milestones") if r["key"] == "f9"]
    sheet: dict[str, object] = json.loads(str(row["signoff"]))
    return sheet


def test_a_new_round_is_told_the_messages_since_the_last_review(repo, monkeypatch):
    _reviewed_f9(repo)
    _say(repo, BEFORE, "Old news.")
    _say(repo, AFTER, "Make it bigger.\nAnd {red}.")
    _say(repo, AFTER, "A reply of the lead.", author="lead")
    _say(repo, LATER, "", points=[{"n": 2, "comment": "Not that one."}])
    _built_more(repo)
    given = _reviews_write(monkeypatch, _round_report("- Bigger."))
    milestone.run_due_review(_config(repo), "f9")
    [prompt] = given
    assert "`### This round`" in prompt and "correct every other section" in prompt
    assert prompt.index("> Make it bigger.\n> And {red}.") < prompt.index("Not that one.")
    assert "Old news." not in prompt and "A reply of the lead." not in prompt
    sheet = _sheet(repo)
    assert sheet["round"] == "- Bigger." and sheet["round_no"] == 2
    assert sheet["asked"] == [
        {"at": AFTER, "text": "Make it bigger.\nAnd {red}."},
        {"at": LATER, "text": "On your point 2: Not that one."},
    ]
    # the next session reads the report again, as sign-off does: the round stays
    close_session(open_session(_config(repo)))
    assert _sheet(repo) == sheet


def test_a_round_approved_with_no_message_stores_an_empty_asked(repo, monkeypatch):
    _reviewed_f9(repo)
    _say(repo, BEFORE, "Old news.")
    _built_more(repo)
    given = _reviews_write(monkeypatch, _round_report("- More."))
    milestone.run_due_review(_config(repo), "f9")
    assert "`### This round`" in given[0] and "Old news." not in given[0]
    assert _sheet(repo)["asked"] == [] and _sheet(repo)["round_no"] == 2


def test_a_first_review_is_told_nothing_of_rounds(repo, monkeypatch):
    git(repo, "tag", "f9-start")
    _merge(repo, "f9-01-a")
    _say(repo, AFTER, "Make it bigger.")
    given = _reviews_write(monkeypatch, REVIEW_DOC)
    milestone.run_due_review(_config(repo), "f9")
    assert "This round" not in given[0] and "Make it bigger." not in given[0]
    assert not {"round", "round_no", "asked"} & _sheet(repo).keys()


def test_a_round_that_wrote_nothing_leaves_the_last_rounds_number(repo, monkeypatch):
    """Round 3 stops at its end-to-end run: the report still says what round 2 did."""
    _reviewed_f9(repo)
    _say(repo, AFTER, "Make it bigger.")
    _built_more(repo)
    _reviews_write(monkeypatch, _round_report("- Bigger."))
    milestone.run_due_review(_config(repo), "f9")
    first = _sheet(repo)
    _built_more(repo, "f9-03-c")
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", False, "boom"))
    assert milestone.run_due_review(_config(repo), "f9") == milestone.E2E_STOP
    assert git(repo, "tag", "--list", "f9-round-3-start").strip()
    assert _sheet(repo) == first and first["round_no"] == 2


def test_this_round_is_read_over_headings_and_over_a_numbered_list():
    headed = _round_report("1. **You asked:** bigger.\n   Done.")
    assert signoff_sections(headed) == {
        "round": "1. **You asked:** bigger.\n   Done.",
        "changed": "- Now.",
    }
    listed = "### This round\n- Bigger.\n\n" + LIST_SHEET
    assert signoff_sections(listed) == {"round": "- Bigger.", **signoff_sections(LIST_SHEET)}


# --- a review Claude can't take now (F53 D1) ------------------------------------------------


@pytest.fixture
def clock(monkeypatch, fake_clock: list[datetime]) -> list[datetime]:
    """`fake_clock` with a patch for no real ``claude -p`` calls."""
    monkeypatch.setattr(waits, "fresh_reading", lambda s: None)
    return fake_clock


def _review_writes(job, repo_, findings: list[dict[str, object]]) -> None:
    out = re.search(r"Write (\S+) as:", job.prompt)
    assert out
    (repo_ / out[1]).write_text(json.dumps({"findings": findings, "stop": None}))
    (repo_ / ".softfield" / "reviews").mkdir(parents=True, exist_ok=True)


LEAK: dict[str, object] = {
    "id": "f9-F1",
    "severity": "should-fix",
    "route": "local",
    "summary": "Leak",
}


def test_a_named_milestones_review_still_waits_for_claude(repo, monkeypatch, clock):
    """`runner milestone` has no queue to go back to: its review sleeps to the reset, before
    its e2e run."""
    _milestone_repo(repo)
    _claude_at(repo, 1.0)
    events: list[tuple[str, bool]] = []

    def run_e2e(*a):
        events.append(("e2e", session.now() > FIVE_RESETS))
        return GateResult("e2e", True, "")

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        events.append(("review", session.now() > FIVE_RESETS))
        _review_writes(job, repo_, [])
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", run_e2e)
    assert milestone.review_milestone(_config(repo), "m1", "m1-start") == "clean"
    assert events == [("e2e", True), ("review", True)]
    [row] = _rows(repo, "work_queue")
    assert row["done"] is not None and row["not_before"] is None


def test_a_last_rounds_fix_merge_gets_its_checkpoint_at_once(repo, monkeypatch):
    """ADR 38's covered merges are those a next round reads: at the round cap there is none.
    The fix finishes the card, so its checkpoint runs at once (bug-65), not after another
    card's merge."""
    _milestone_repo(repo)
    cfg = _config(repo)
    state_path = cfg.runs_dir / "state.json"
    state = load_state(state_path)
    state.review_counts["m1"] = [3, 2]  # two of the three rounds run
    save_state(state, state_path)
    seen: list[str] = []
    checkpoints: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        if "doing a checkpoint" in job.prompt:
            checkpoints.append(job.prompt)
            return JobResult(ok=True, text="", duration_s=1.0)
        milestone_ticket(repo_, "ready", "m1-05-fix", "m1")
        _review_writes(job, repo_, [{**LEAK, "id": "m1-F1"}])
        return JobResult(ok=True, text="", duration_s=1.0)

    def run_task(s, task):
        git(
            repo,
            "mv",
            f".softfield/tasks/ready/{task.path.name}",
            f".softfield/tasks/done/{task.path.name}",
        )
        git(repo, "commit", "-q", "-m", f"{task.id}: done")
        s.state.unchecked.append(f"{task.id} abc123 local-m")
        seen.append(task.id)
        return TaskRecord(id=task.id, milestone=task.milestone, result="done")

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(loop, "run_task", run_task)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    stop = milestone.review_milestone(cfg, "m1", "m1-start")
    assert stop == "review round cap (3) reached" and seen == ["m1-05-fix"]
    assert len(checkpoints) == 1 and "m1-05-fix" in checkpoints[0]
    assert load_state(state_path).unchecked == []


def _fix_review(repo, monkeypatch, *, agent: str, over: bool, runs: bool):
    """m1's review, whose round 1 writes ``m1-05-fix`` for ``agent``; the week is over its
    pace line or not (``over``), and the queue runs the fix or leaves it in ready/ (``runs``).
    Returns the prompts of its review jobs."""
    _milestone_repo(repo)
    prompts: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        prompts.append(job.prompt)
        if len(prompts) == 1:
            path = repo_ / ".softfield" / "tasks" / "ready" / "m1-05-fix.md"
            milestone_ticket(repo_, "ready", "m1-05-fix", "m1")
            path.write_text(
                path.read_text().replace("milestone: m1\n", f"milestone: m1\nagent: {agent}\n")
            )
            _review_writes(job, repo_, [{**LEAK, "id": "m1-F1"}])
        else:
            _review_writes(job, repo_, [{**LEAK, "id": "m1-F1", "resolved": True}])
        return JobResult(ok=True, text="", duration_s=1.0)

    def work_queue(s, milestone=None):
        if runs and (s.tasks_dir("ready") / "m1-05-fix.md").is_file():
            git(repo, "mv", ".softfield/tasks/ready/m1-05-fix.md", ".softfield/tasks/done/")
            git(repo, "commit", "-q", "-m", "m1-05-fix: done")
        return False

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "work_queue", work_queue)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    monkeypatch.setattr(
        milestone, "_passed_over", lambda *a: "over the pace line" if over else None
    )
    return prompts


def _round_2_once_the_fix_is_done(repo, cfg, prompts: list[str], *, park: bool) -> None:
    """The review returned PARKED after round 1: no stop, its row done, not due while its fix
    is in ready/, then due again and on from round 2."""
    assert len(prompts) == 1
    state = load_state(cfg.runs_dir / "state.json")
    assert "m1" not in state.review_stop and state.review_counts["m1"] == [1]
    assert all(row["done"] is not None for row in _rows(repo, "work_queue"))
    assert milestone.due_reviews(repo, state) == []  # the fix is still in ready/
    git(repo, "mv", ".softfield/tasks/ready/m1-05-fix.md", ".softfield/tasks/done/")
    git(repo, "commit", "-q", "-m", "m1-05-fix: done")
    assert milestone.due_reviews(repo, state) == ["m1"]
    assert milestone.review_milestone(cfg, "m1", "m1-start", park=park) == "clean"
    assert len(prompts) == 2 and "Round 2" in prompts[1]


def test_a_review_waits_for_a_lead_fix_the_week_holds(repo, monkeypatch):
    """F219 D3, under `runner milestone`: over the pace line the lead fix stays in ready/, so
    round 2 would read no fixes: the review ends with no stop, and goes on from round 2 once the
    fix is done."""
    prompts = _fix_review(repo, monkeypatch, agent="lead", over=True, runs=False)
    cfg = _config(repo)
    assert milestone.review_milestone(cfg, "m1", "m1-start") == milestone.PARKED
    _round_2_once_the_fix_is_done(repo, cfg, prompts, park=False)


def test_a_lead_fix_that_runs_leaves_round_2_as_before(repo, monkeypatch):
    """`runner milestone` runs its review's fixes inside the review (F191 D7)."""
    prompts = _fix_review(repo, monkeypatch, agent="lead", over=True, runs=True)
    assert milestone.review_milestone(_config(repo), "m1", "m1-start") == "clean"
    assert len(prompts) == 2


def test_a_developers_fix_never_parks_the_review(repo, monkeypatch):
    """The pace line passes over lead tickets only."""
    prompts = _fix_review(repo, monkeypatch, agent="developer", over=True, runs=False)
    milestone.review_milestone(_config(repo), "m1", "m1-start")
    assert len(prompts) == 2


def test_a_lead_fix_with_the_week_under_its_line_does_not_park(repo, monkeypatch):
    prompts = _fix_review(repo, monkeypatch, agent="lead", over=False, runs=False)
    milestone.review_milestone(_config(repo), "m1", "m1-start")
    assert len(prompts) == 2


@pytest.mark.parametrize("agent", ["developer", "lead"])
def test_under_softfield_run_a_round_hands_its_fix_to_the_main_queue(repo, monkeypatch, agent):
    """F191 D7: on 2026-11-10 F9's review ran f9-35 and f9-36 itself for three hours while the
    owner's requests waited. Now a round that files a fix runs no queue: the review returns
    PARKED, its row done and no stop, its card under review, and goes on from round 2 once the
    fix is done. Whatever the week's pace."""
    prompts = _fix_review(repo, monkeypatch, agent=agent, over=False, runs=True)
    monkeypatch.setattr(milestone, "work_queue", lambda *a, **k: pytest.fail("a queue ran"))
    cfg = _config(repo)
    assert milestone.review_milestone(cfg, "m1", "m1-start", park=True) == milestone.PARKED
    assert review_job.under_review(load_state(cfg.runs_dir / "state.json")) == {"m1"}
    _round_2_once_the_fix_is_done(repo, cfg, prompts, park=True)
    assert review_job.under_review(load_state(cfg.runs_dir / "state.json")) == set()


def test_under_softfield_run_a_last_rounds_fix_runs_in_the_main_queue(repo, monkeypatch):
    """F191 D7: a last round records its stop and returns; its fix waits in ready/ for the main
    queue, in the board's order, and its merge counts toward a checkpoint (ADR 38)."""
    _milestone_repo(repo)
    cfg = _config(repo)
    state_path = cfg.runs_dir / "state.json"
    state = load_state(state_path)
    state.review_counts["m1"] = [3, 2]  # two of the three rounds run
    save_state(state, state_path)

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        milestone_ticket(repo_, "ready", "m1-05-fix", "m1")
        _review_writes(job, repo_, [{**LEAK, "id": "m1-F1"}])
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "work_queue", lambda *a, **k: pytest.fail("a queue ran"))
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    stop = milestone.review_milestone(cfg, "m1", "m1-start", park=True)
    assert stop == "review round cap (3) reached"
    state = load_state(state_path)
    assert state.review_stop["m1"] == stop and review_job.under_review(state) == set()
    assert (repo / ".softfield" / "tasks" / "ready" / "m1-05-fix.md").is_file()


def test_under_softfield_run_a_round_with_no_fix_goes_on_to_the_next(repo, monkeypatch):
    """No ticket of the card left in ready/: nothing to hand over, the next round runs."""
    prompts = _fix_review(repo, monkeypatch, agent="developer", over=False, runs=True)
    (repo / ".softfield" / "tasks" / "ready").mkdir(parents=True, exist_ok=True)

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        prompts.append(job.prompt)
        _review_writes(job, repo_, [{**LEAK, "id": "m1-F1"}])
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "work_queue", lambda *a, **k: pytest.fail("a queue ran"))
    stop = milestone.review_milestone(_config(repo), "m1", "m1-start", park=True)
    assert len(prompts) == 2 and stop == "findings did not decrease (1 -> 1)"


def test_a_restart_with_no_round_left_stops_instead_of_restarting_again(repo, monkeypatch):
    """A last round's lead fix that changed the runner stops at `restart`; the restarted run
    has no round left, and must end the review or `runner run` restarts for ever."""
    _milestone_repo(repo)
    cfg = _config(repo)
    state_path = cfg.runs_dir / "state.json"
    state = load_state(state_path)
    state.review_counts["m1"] = [3, 2, 1]
    state.review_stop["m1"] = milestone.RESTART
    save_state(state, state_path)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    assert milestone.review_milestone(cfg, "m1", "m1-start") == "review rounds used up"
    assert load_state(state_path).review_stop["m1"] == "review rounds used up"


def test_a_review_parked_between_rounds_resumes_at_its_round_on_its_own_fixes(
    repo, monkeypatch, clock, capsys
):
    """F53 D1, through `runner run`: round 1 leaves Claude at 80%, so round 2 parks. A ticket
    of another milestone merges meanwhile; after the reset round 2 runs, not round 1 again,
    and its prompt names the fix merge of its own milestone only."""
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    milestone_ticket(repo, "ready", "f10-01-next", "f10")
    (repo / ".softfield" / "project.toml").write_text("")  # `cli._repo` looks for it
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tickets")
    events: list[str] = []
    merges: dict[str, str] = {}
    prompts: list[str] = []

    def run_task(s, task):
        events.append(f"{task.id} at {session.now():%H:%M}")
        git(
            repo,
            "mv",
            f".softfield/tasks/ready/{task.path.name}",
            f".softfield/tasks/done/{task.path.name}",
        )
        git(repo, "commit", "-q", "-m", f"{task.id}: done\n\nAgent: local-m\nTask: {task.id}")
        merges[task.id] = git(repo, "rev-parse", "HEAD").strip()
        return TaskRecord(id=task.id, milestone=task.milestone, result="done")

    def run_e2e(*a):
        events.append("e2e")
        return GateResult("e2e", True, "")

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        prompts.append(job.prompt)
        found = re.search(r"milestone (\S+) of this project.*Round (\d)", job.prompt, re.S)
        assert found
        key, round_no = found.groups()
        events.append(f"{key} round {round_no}")
        if len(prompts) == 1:  # F9's round 1 files a fix ticket and uses up Claude's room
            milestone_ticket(repo_, "ready", "f9-02-fix", "f9")
            _claude_at(repo_, 1.0)
            _review_writes(job, repo_, [LEAK])
        else:
            _review_writes(job, repo_, [{**LEAK, "resolved": True}] if key == "f9" else [])
        return JobResult(ok=True, text="", duration_s=1.0)

    record = owner.record_verdict

    def record_verdict(repo_, text):
        events.append("verdict")
        return record(repo_, text)

    monkeypatch.chdir(repo)
    monkeypatch.setattr(cli, "load_config", lambda repo_: _config(repo))
    monkeypatch.setattr(loop, "run_task", run_task)
    monkeypatch.setattr(milestone, "run_e2e", run_e2e)
    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(owner, "record_verdict", record_verdict)
    monkeypatch.setattr(milestone, "wait_for_room", lambda *a: pytest.fail("the runner slept"))
    assert cli.main(["run", "--here"]) == 0
    assert events == [
        "e2e",
        "f9 round 1",
        "f9-02-fix at 12:00",
        # round 2 parks, with no e2e run and no verdict: the line goes on
        "f10-01-next at 12:00",
        "e2e",
        "f9 round 2",
        "verdict",
        "e2e",
        "f10 round 1",
        "verdict",
    ]
    assert clock[0] > FIVE_RESETS
    assert "the review of f9 waits for Claude · resumes 14:00" in capsys.readouterr().out
    again = prompts[1]
    assert f"- f9-02-fix: `git show {merges['f9-02-fix'][:9]}`" in again
    assert "f10-01-next" not in again and merges["f10-01-next"][:9] not in again
    state = load_state(_config(repo).runs_dir / "state.json")
    assert state.review_counts["f9"] == [1, 0] and state.review_stop["f9"] == "clean"
    assert all(row["done"] is not None for row in _rows(repo, "work_queue"))
    assert git(repo, "status", "--porcelain") == ""


# --- a limit inside a review's round (F191 D4) ------------------------------------------------


def _resumed_review_writes(log_path) -> None:
    """A clean round's file, where its first prompt said: a resume's prompt doesn't repeat it."""
    found = re.match(r"claude-review-(\w+)-review-r(\d)", log_path.name)
    assert found
    out = log_path.parent / f"review-{found[1]}-r{found[2]}.json"
    out.write_text(json.dumps({"findings": [], "stop": None}))


def test_a_review_refused_mid_round_parks_and_the_line_goes_on(repo, monkeypatch, clock, capsys):
    """F191 D4, through `runner run`: on 30 Oct a refusal inside a round slept 28 hours and
    stopped every project. Now the review parks until the reset, a developer ticket runs
    meanwhile, and the same round goes on after it, its session resumed, counted once."""
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    milestone_ticket(repo, "ready", "f10-01-next", "f10")
    (repo / ".softfield" / "project.toml").write_text("")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tickets")
    _claude_at(repo, 0.50)  # room for the round: the refusal is what rests the window
    events: list[str] = []
    calls: list[tuple[str, str | None]] = []
    stops: list[dict[str, str]] = []

    def run_task(s, task):
        events.append(f"{task.id} at {session.now():%H:%M}")
        stops.append(dict(s.state.review_stop))
        git(
            repo,
            "mv",
            f".softfield/tasks/ready/{task.path.name}",
            f".softfield/tasks/done/{task.path.name}",
        )
        git(repo, "commit", "-q", "-m", f"{task.id}: done\n\nAgent: local-m\nTask: {task.id}")
        return TaskRecord(id=task.id, milestone=task.milestone, result="done")

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        found = re.match(r"claude-review-(\w+)-review-r(\d)", log_path.name)  # a resume's too
        assert found
        key, round_no = found.groups()
        calls.append((f"{key} round {round_no}", resume))
        if len(calls) == 1:  # Claude refuses F9's round 1 half-way, the reset given
            events.append(f"{key} round {round_no} refused")
            refusal = Refusal("five_hour", FIVE_RESETS)
            return JobResult(ok=False, text="", duration_s=1.0, refusal=refusal, session_id="s-1")
        events.append(f"{key} round {round_no}")
        _resumed_review_writes(log_path)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.chdir(repo)
    monkeypatch.setattr(cli, "load_config", lambda repo_: _config(repo))
    monkeypatch.setattr(loop, "run_task", run_task)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "wait_for_room", lambda *a: pytest.fail("the runner slept"))
    assert cli.main(["run", "--here"]) == 0
    assert events[:2] == ["f9 round 1 refused", "f10-01-next at 12:00"]
    assert "f9 round 1" in events[2:] and "f9 round 2" not in events
    assert stops == [{}]  # no stop recorded while it was parked
    assert calls[0] == ("f9 round 1", None)
    assert ("f9 round 1", "s-1") in calls  # the same round, its session resumed
    assert clock[0] >= FIVE_RESETS
    assert "f9-review-r1 parked" in capsys.readouterr().out
    state = load_state(_config(repo).runs_dir / "state.json")
    assert state.review_counts["f9"] == [0] and state.review_stop["f9"] == "clean"
    assert state.parked == {} and state.interrupted == {}
    assert all(row["done"] is not None for row in _rows(repo, "work_queue"))


def _refused_once(monkeypatch, first: JobResult) -> list[str | None]:
    """A review whose first call ends with ``first``; the next writes a clean round. Returns
    the session each call resumed."""
    resumed: list[str | None] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        resumed.append(resume)
        if len(resumed) == 1:
            return first
        _resumed_review_writes(log_path)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    return resumed


NO_TIME = JobResult(
    ok=False, text="", duration_s=1.0, refusal=Refusal("five_hour", None), session_id="s-1"
)
LOGGED_OUT = JobResult(ok=False, text="", duration_s=1.0, login_expired=True, session_id="s-1")


@pytest.mark.parametrize(
    ("first", "until", "login"),
    [(NO_TIME, timedelta(seconds=1), False), (LOGGED_OUT, claude_job.LOGIN_CHECK, True)],
    ids=["a limit with no time", "an expired login"],
)
def test_a_review_stopped_mid_round_parks_its_row_and_goes_on_from_that_round(
    repo, monkeypatch, clock, first, until, login
):
    """F191 D4: a refusal with no time parks for `_park`'s minimum (``backoff_min``, 1 s
    here); an expired login parks until the next check of the login, and goes on once it
    works. Neither is a ticket: `state.parked` keeps nothing for the review."""
    _milestone_repo(repo)
    cfg = _config(repo)
    resumed = _refused_once(monkeypatch, first)
    assert milestone.review_milestone(cfg, "m1", "m1-start", park=True) == milestone.PARKED
    state = load_state(cfg.runs_dir / "state.json")
    assert state.parked == {} and "m1" not in state.review_stop
    assert state.review_counts["m1"] == []
    assert state.interrupted["review:m1-review-r1"]["session_id"] == "s-1"
    [row] = _rows(repo, "work_queue")
    assert row["kind"] == "review" and row["subject"] == "m1" and row["done"] is None
    assert row["not_before"] == (THURSDAY + until).isoformat()
    assert bool(state.queued["review:m1"].get(claude_job.LOGIN_HELD)) is login
    if login:  # the next check finds the owner logged in again
        monkeypatch.setattr(waits, "probe", lambda *a: JobResult(ok=True, text="", duration_s=0))
        s = open_session(cfg, None)
        waits.check_login(s)
        close_session(s)
    else:
        clock[0] += timedelta(seconds=2)
    assert milestone.review_milestone(cfg, "m1", "m1-start", park=True) == "clean"
    assert resumed == [None, "s-1"]
    state = load_state(cfg.runs_dir / "state.json")
    assert state.review_counts["m1"] == [0] and state.interrupted == {}
    assert all(row["done"] is not None for row in _rows(repo, "work_queue"))


@pytest.mark.parametrize("written_on", [1, 2], ids=["before the limit", "after the resume"])
def test_a_resumed_reviews_findings_are_found_in_the_earlier_runs_folder(
    repo, monkeypatch, clock, capsys, written_on
):
    """F97 (2026-11-24): parked by a limit, the review resumed in a new run and wrote its
    findings where its first prompt said, the earlier run's folder; the round stopped as
    "output unusable". A file left in the old folder is brought over, one written before the
    limit too (F331's review)."""
    _milestone_repo(repo)
    cfg = _config(repo)
    calls: list[Path] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        calls.append(log_path.parent)
        if len(calls) == written_on:
            found = calls[0] / "review-m1-r1.json"
            found.write_text(json.dumps({"findings": [], "stop": None}))
            if written_on == 1:  # the limit was hours ago
                os.utime(found, (time.time() - 7200,) * 2)
        if len(calls) == 1:
            return NO_TIME
        (repo / "reviewed.txt").write_text("the round's own edit\n")
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    assert milestone.review_milestone(cfg, "m1", "m1-start", park=True) == milestone.PARKED
    clock[0] += timedelta(seconds=2)
    assert milestone.review_milestone(cfg, "m1", "m1-start", park=True) == "clean"
    first_run, second_run = calls
    assert first_run != second_run
    assert (second_run / "review-m1-r1.json").is_file()
    assert not (first_run / "review-m1-r1.json").exists()
    assert "findings were in an earlier run's folder: moved" in capsys.readouterr().out
    state = load_state(cfg.runs_dir / "state.json")
    assert state.review_counts["m1"] == [0] and state.review_stop == {"m1": "clean"}
    assert "review M1 round 1" in git(repo, "log", "--format=%s").splitlines()  # F312 D1


# --- the owner's skip of a review's round (F416) ----------------------------------------------


def _skipped_once(
    repo, monkeypatch, key: str, stop: Callable[[session.Session], object] | None = None
) -> tuple[list[tuple[str, str | None, str]], list[str]]:
    """Reviews whose first Claude call edits a file, names its session in its log and is skipped
    by the owner while it runs (or has ``stop`` done to it); later ones write a clean round.
    Returns each call's (round, resumed session, prompt) and the skips' answers."""
    calls: list[tuple[str, str | None, str]] = []
    answers: list[str] = []
    opened: list[session.Session] = []
    real_open = session.open_session

    def open_review(*args):
        opened.append(real_open(*args))
        return opened[-1]

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        found = re.match(r"claude-review-(\w+)-review-r(\d)", log_path.name)
        assert found
        calls.append((f"{found[1]} round {found[2]}", resume, job.prompt))
        if len(calls) == 1:
            init = {"type": "system", "subtype": "init", "session_id": "s-1"}
            log_path.write_text(json.dumps(init) + "\n")
            (repo_ / "reviewed.txt").write_text("half a round's edit\n")
            if stop is None:
                answers.append(session.ask_skip(opened[-1], f"review · {key}"))
            else:
                stop(opened[-1])
        else:
            _resumed_review_writes(log_path)
        return JobResult(ok=True, text="", duration_s=1.0, session_id="s-1")

    monkeypatch.setattr(milestone, "open_session", open_review)
    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    return calls, answers


def test_a_skipped_review_keeps_its_row_its_edits_and_counts_no_round(repo, monkeypatch, clock):
    """F416 D1, D3: it ends as a round stopped by a limit does, and its job says who stopped it."""
    _milestone_repo(repo)
    cfg = _config(repo)
    calls, answers = _skipped_once(repo, monkeypatch, "m1")
    assert milestone.review_milestone(cfg, "m1", "m1-start", park=True) == milestone.PARKED
    assert answers == [session.SKIPPING] and len(calls) == 1
    state = load_state(cfg.runs_dir / "state.json")
    assert "m1" not in state.review_stop and state.review_counts["m1"] == []
    assert state.skipped == "review · m1" and state.in_flight is None
    assert state.interrupted["review:m1-review-r1"]["session_id"] == "s-1"
    assert state.interrupted["review:m1-review-r1"]["branch"] == "interrupted/review-m1"
    [row] = _rows(repo, "work_queue")
    assert row["kind"] == "review" and row["done"] is None and row["not_before"] is None
    [job] = _rows(repo, "jobs")
    assert job["note"] == session.SKIPPED_BY_YOU
    assert git(repo, "branch", "--show-current").strip() == "main"
    assert git(repo, "status", "--porcelain") == ""
    assert "reviewed.txt" in git(repo, "show", "--name-only", "interrupted/review-m1")
    reports = (repo / ".softfield" / "var" / "sessions").glob("*.md")
    assert any(session.SKIPPED_BY_YOU in r.read_text() for r in reports)


@pytest.mark.parametrize("with_a_ticket", [True, False], ids=["another job", "nothing else"])
def test_a_skipped_review_lets_the_next_job_go_then_resumes_its_round(
    repo, monkeypatch, clock, with_a_ticket
):
    """F416 D2, through `softfield run`'s round, a new session opened after the review: the
    skipped review is passed over once, and with nothing else to run it goes on at once."""
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    if with_a_ticket:
        milestone_ticket(repo, "ready", "f10-01-next", "f10")
    (repo / ".softfield" / "project.toml").write_text("")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tickets")
    calls, answers = _skipped_once(repo, monkeypatch, "f9")
    ran: list[tuple[str, int]] = []

    def run_task(s, task):
        procs.check_cut()  # the skip was the review's: it stops no later job
        ran.append((task.id, len(calls)))
        git(
            repo,
            "mv",
            f".softfield/tasks/ready/{task.path.name}",
            f".softfield/tasks/done/{task.path.name}",
        )
        git(repo, "commit", "-q", "-m", f"{task.id}: done\n\nAgent: local-m\nTask: {task.id}")
        return TaskRecord(id=task.id, milestone=task.milestone, result="done")

    cfg = _config(repo)

    def review(cfg_, key: str, served: frozenset[int]) -> bool:
        milestone.run_due_review(cfg_, key, served)
        return False

    monkeypatch.setattr(loop, "run_task", run_task)
    assert loop.run_projects(lambda: [cfg], review) is False
    assert answers == [session.SKIPPING]
    assert ran == ([("f10-01-next", 1)] if with_a_ticket else [])
    (first, again) = calls[:2]
    assert (first[0], first[1]) == ("f9 round 1", None)
    assert (again[0], again[1]) == ("f9 round 1", "s-1")
    assert "paused by the owner" in again[2] and "interrupted/review-f9" in again[2]
    state = load_state(cfg.runs_dir / "state.json")
    assert state.review_counts["f9"] == [0] and state.review_stop["f9"] == "clean"
    assert state.skipped is None and state.interrupted == {}


def test_a_review_with_no_queue_to_go_back_to_cant_be_skipped(repo, monkeypatch, clock):
    """`softfield milestone` (F416): the skip is answered, and the round goes on."""
    _milestone_repo(repo)
    calls, answers = _skipped_once(repo, monkeypatch, "m1")
    opened_writes = claude.run_claude

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        result = opened_writes(job, repo_, timeout, log_path, now, resume=resume)
        _resumed_review_writes(log_path)
        return result

    monkeypatch.setattr(claude, "run_claude", run_claude)
    assert milestone.review_milestone(_config(repo), "m1", "m1-start") == "clean"
    assert answers == [session.SKIP_NOT_HERE] and len(calls) == 1


@pytest.mark.parametrize("subject", ["review F9 round 1", "review f9-queue round 1 (by Claude)"])
def test_a_restarted_review_finds_its_last_round_under_either_subject(repo, subject):
    """F312 D1: a round's commit reads `review F9 round 1` now; history is never rewritten, so
    a review restarted after a round committed under the old subject still finds it. A round
    whose findings went unread, or round 10, isn't round 1."""
    git(repo, "commit", "-q", "--allow-empty", "-m", subject)
    since = git(repo, "rev-parse", "HEAD").strip()
    git(repo, "commit", "-q", "--allow-empty", "-m", "review F9 round 1, its findings unread")
    git(repo, "commit", "-q", "--allow-empty", "-m", "review F9 round 10")
    git(repo, "commit", "-q", "--allow-empty", "-m", "review f9-queue round 10 (by Claude)")
    s = open_session(_config(repo), None)
    assert milestone._last_round(s.git, "f9-queue", 1, "f9-start") == f"{since}^"
    assert milestone._is_runner_commit(subject)


def test_a_review_round_with_no_findings_commits_its_edits_as_its_own(repo, monkeypatch, clock):
    """F97: a round whose findings can't be read stops, and its edits are committed as the
    review's, not left for the session report's commit to sweep up."""
    _milestone_repo(repo)
    cfg = _config(repo)

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        (repo / "reviewed.txt").write_text("the round's own edit\n")
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    stop = milestone.review_milestone(cfg, "m1", "m1-start", park=True)
    assert stop.startswith("review output unusable: cannot read")
    edit = git(repo, "log", "--format=%s", "--", "reviewed.txt").strip()
    assert edit == "review M1 round 1, its findings unread"
    # F312 D3: co-authored by the agent the review's job ran on, though no agent was passed
    body = git(repo, "log", "-1", "--format=%b", "--", "reviewed.txt")
    assert "Agent: claude-headless\nCo-Authored-By: Claude " in body
    assert body.rstrip().endswith(" <noreply@anthropic.com>")


def test_a_named_milestones_review_refused_mid_round_still_waits(repo, monkeypatch, clock):
    """`runner milestone` has no queue to go back to: the round waits for the reset where it
    is, and goes on with its session."""
    _milestone_repo(repo)
    refused = JobResult(
        ok=False,
        text="",
        duration_s=1.0,
        refusal=Refusal("five_hour", FIVE_RESETS),
        session_id="s-1",
    )
    resumed = _refused_once(monkeypatch, refused)
    assert milestone.review_milestone(_config(repo), "m1", "m1-start") == "clean"
    assert resumed == [None, "s-1"] and clock[0] > FIVE_RESETS


def test_a_later_round_with_only_its_own_merges_reads_the_diff_since_the_last_round(repo):
    """Nothing else merged between the rounds: the fix diffs, as before F53."""
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "review f9 round 1 (by Claude)")
    since = git(repo, "rev-parse", "HEAD").strip()
    git(repo, "commit", "-q", "--allow-empty", "-m", "f9-01-a: a fix\n\nTask: f9-01-a")
    s = open_session(_config(repo), None)
    assert milestone._last_round(s.git, "f9", 1, "f9-start") == f"{since}^"
    assert milestone._last_round(s.git, "f9", 0, "f9-start") == "f9-start"
    assert milestone._last_round(s.git, "f9", 2, "f9-start") == "f9-start"  # no such commit
    scope = milestone._fix_scope(s, "f9", since)
    assert scope.startswith(f"Re-review only the fix diffs `git diff {since}..main`")
    git(repo, "commit", "-q", "--allow-empty", "-m", "f10-01-x: other\n\nTask: f10-01-x")
    assert "`git diff" not in milestone._fix_scope(s, "f9", since)


# --- Run this now stops a review (F416) -------------------------------------------------------


def _press_run_now(s: session.Session, project: str, key: str) -> int:
    """The owner's Run this now on ``key`` in ``project``, and the beat that sees it."""
    conn = metrics.open_db(s.cfg.metrics_db)
    try:
        project_id = metrics.upsert_project(conn, project)
        at = session.now().isoformat()
        asked = metrics.add_request(conn, project_id, "run_now", key, None, at)
        session.take_run_now(s, conn)
    finally:
        conn.close()
    return asked


@pytest.mark.parametrize("where", ["another project", "the same project"])
def test_a_run_now_stops_a_review_which_goes_on_from_its_round_after_the_row(
    repo, tmp_path_factory, monkeypatch, clock, where
):
    """Through `softfield run`'s rounds: the row asked for is the next to start, then the review
    again, same round and same Claude session, and it was neither stopped nor passed over."""
    second = _second_project(repo, tmp_path_factory)
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    there = second if where == "another project" else _config(repo)
    for name in ("f10-01-first", "f10-02-asked"):
        milestone_ticket(there.repo, "ready", name, "f10")
    (repo / ".softfield" / "project.toml").write_text("")
    for folder in {repo, there.repo}:
        git(folder, "add", "-A")
        git(folder, "commit", "-q", "-m", "tickets")
    cfg = _config(repo)
    asked: list[int] = []
    events: list[str] = []

    def press(s: session.Session) -> None:
        events.append("review")
        asked.append(_press_run_now(s, there.project_name, "f10-02-asked"))

    calls, _ = _skipped_once(repo, monkeypatch, "f9", stop=press)

    def run_task(s, task):
        procs.check_cut()  # the stop was the review's: it cuts no later job
        if events == ["review"]:
            state = load_state(cfg.runs_dir / "state.json")
            assert state.skipped is None and "f9" not in state.review_stop
            assert state.review_counts["f9"] == []
        events.append(task.id)
        ready = f".softfield/tasks/ready/{task.path.name}"
        git(s.repo, "mv", ready, f".softfield/tasks/done/{task.path.name}")
        git(s.repo, "commit", "-q", "-m", f"{task.id}: done\n\nAgent: local-m\nTask: {task.id}")
        return TaskRecord(id=task.id, milestone=task.milestone, result="done")

    def review(cfg_, key: str, served: frozenset[int]) -> bool:
        if events:
            events.append(f"review again {key}")
        milestone.run_due_review(cfg_, key, served)
        return False

    monkeypatch.setattr(loop, "run_task", run_task)
    assert loop.run_projects(lambda: [cfg, second], review) is False
    assert events[:3] == ["review", "f10-02-asked", "review again f9"]
    assert _result(repo, asked[0]) == session.RUN_NOW_STARTED
    (first, again) = calls[:2]
    assert (first[0], first[1]) == ("f9 round 1", None)
    assert (again[0], again[1]) == ("f9 round 1", "s-1")
    assert load_state(cfg.runs_dir / "state.json").review_stop["f9"] == "clean"


def _press_pause(s: session.Session, project: str, kind: str = "pause") -> None:
    """The owner's Pause (or Resume) sent from ``project``'s page, and the look that sees it."""
    conn = metrics.open_db(s.cfg.metrics_db)
    try:
        project_id = metrics.upsert_project(conn, project)
        metrics.add_request(conn, project_id, kind, None, None, session.now().isoformat())
        session.take_pause(s, conn)
    finally:
        conn.close()


@pytest.mark.parametrize("kind", ["pause", "pause_project"])
def test_a_pause_stops_a_reviews_round_which_goes_on_after_the_resume(
    repo, tmp_path_factory, monkeypatch, clock, kind
):
    """ADR 64 items 1, 3 and 4, through `softfield run`'s rounds: no stop recorded, the round not
    counted, its row open; after the resume, the same round in the same Claude session."""
    second = _second_project(repo, tmp_path_factory)
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    (repo / ".softfield" / "project.toml").write_text("")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "tickets")
    cfg = _config(repo)
    there = second if kind == "pause" else cfg  # the factory's pause: any project's row
    opened: list[session.Session] = []

    def press(s: session.Session) -> None:
        opened.append(s)
        _press_pause(s, there.project_name, kind)

    calls, _ = _skipped_once(repo, monkeypatch, "f9", stop=press)
    held: list[int] = []

    def poll() -> None:
        if held:
            raise KeyboardInterrupt
        held.append(len(calls))
        state = load_state(cfg.runs_dir / "state.json")
        assert "f9" not in state.review_stop and state.review_counts["f9"] == []
        assert state.skipped is None and state.in_flight is None
        [row] = [r for r in _rows(repo, "work_queue") if r["kind"] == "review"]
        assert row["done"] is None
        [job] = _rows(repo, "jobs")
        assert job["note"] == metrics.PAUSED_BY_YOU
        assert git(repo, "branch", "--show-current").strip() == "main"
        assert git(repo, "status", "--porcelain") == ""
        reports = (repo / ".softfield" / "var" / "sessions").glob("*.md")
        assert any(metrics.PAUSED_BY_YOU in r.read_text() for r in reports)
        _press_pause(opened[0], there.project_name, kind.replace("pause", "resume"))

    def review(cfg_, key: str, served: frozenset[int]) -> bool:
        milestone.run_due_review(cfg_, key, served)
        return False

    monkeypatch.setattr(loop, "_idle_wait", poll)
    assert loop.run_projects(lambda: [cfg, second], review) is False
    assert held == [1]
    assert [(name, resume) for name, resume, _ in calls[:2]] == [
        ("f9 round 1", None),
        ("f9 round 1", "s-1"),
    ]
    assert load_state(cfg.runs_dir / "state.json").review_stop["f9"] == "clean"


def test_a_pause_lets_a_softfield_milestone_review_end_its_round(repo, monkeypatch, clock):
    """ADR 64 item 2: it has no queue to go back to, so the pause takes hold after the round."""
    _milestone_repo(repo)
    cfg = _config(repo)
    held: list[object] = []
    clock_sleep = time.sleep  # the fixture's

    def poll(seconds: float) -> None:
        if not held:
            held.append(_rows(repo, "runs")[-1]["activity"])
            conn = metrics.open_db(cfg.metrics_db)
            project = metrics.upsert_project(conn, cfg.project_name)
            at = session.now().isoformat()
            metrics.add_request(conn, project, "resume", None, None, at)
            conn.close()
        clock_sleep(seconds)

    monkeypatch.setattr("time.sleep", poll)
    _skipped_once(repo, monkeypatch, "m1", stop=lambda s: _press_pause(s, cfg.project_name))
    paused_claude = claude.run_claude

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        result = paused_claude(job, repo_, timeout, log_path, now, resume=resume)
        _resumed_review_writes(log_path)
        return result

    monkeypatch.setattr(claude, "run_claude", run_claude)
    assert milestone.review_milestone(cfg, "m1", "m1-start") == "clean"
    [job] = _rows(repo, "jobs")
    assert job["outcome"] == "passed" and held == [dispatch.PAUSED]


@pytest.mark.parametrize(
    ("park", "own", "stops"),
    [(True, True, True), (True, False, False), (False, True, False)],
    ids=["its own project's row", "another project's row", "softfield milestone"],
)
def test_a_review_outside_the_rounds_stops_only_for_its_own_queues_rows(
    repo, monkeypatch, clock, park, own, stops
):
    """A single project's `runner run` serves that project alone, whatever an older plan names;
    `softfield milestone` has no queue to go back to."""
    _milestone_repo(repo)
    cfg = _config(repo)
    there = cfg.project_name if own else "elsewhere"
    asked: list[int] = []

    def press(s: session.Session) -> None:
        line = dispatch.PlanLine(there, "ticket", "m2-01-next", "", None, "go", None, "why", None)
        plan = dispatch.FactoryPlan(session.now(), 0, "Your board's order", (), (line,))
        conn = metrics.open_db(cfg.metrics_db)  # this is the job's thread
        try:
            metrics.store_queue_plan(conn, plan)
        finally:
            conn.close()
        asked.append(_press_run_now(s, there, "m2-01-next"))

    _skipped_once(repo, monkeypatch, "m1", stop=press)
    pressed_claude = claude.run_claude

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        result = pressed_claude(job, repo_, timeout, log_path, now, resume=resume)
        _resumed_review_writes(log_path)
        return result

    monkeypatch.setattr(claude, "run_claude", run_claude)
    stop = milestone.review_milestone(cfg, "m1", "m1-start", park=park)
    assert stop == (milestone.PARKED if stops else "clean")
    assert _result(repo, asked[0]) is None  # the pick that starts its row answers it
