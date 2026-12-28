"""The owner's side (ADR 12 items 13 and 14): the verdict, sign-off and ADR decisions."""

import json
import sqlite3
from datetime import date
from pathlib import Path

import pytest

from runner import card_docs, metrics, owner, ticket_checks
from runner.config import project_name
from runner.state import State
from runner.tasks import append_footer
from tests.runner.conftest import git, write_task

TODAY = date(2026, 10, 1)


def _review(repo: Path) -> None:
    (repo / ".softfield" / "reviews").mkdir(parents=True, exist_ok=True)
    (repo / ".softfield" / "reviews" / "m1.md").write_text(
        "# Milestone 1\n\n- **Status:** review done, waiting for sign-off.\n\n"
        "## Sign-off sheet\n\n### 2. How to test it yourself\n1. Pair a phone.\n2. Send.\n\n"
        "### 3. Left for later\n- nothing\n"
    )


def test_a_clean_milestone_is_ready_for_sign_off(repo: Path):
    _review(repo)
    code, text = owner.verdict(repo, "m1", State(), "clean")
    assert code == 0
    assert text.startswith("✅ READY FOR SIGN-OFF")
    assert "1. Pair a phone.\n" in text and "Left for later" not in text
    assert text.rstrip().endswith("Then: softfield signoff 1")


def test_a_verdict_goes_to_this_machines_latest_report_with_no_commit(repo: Path):
    """F453 D3: with no report yet it records nothing, and an old one in git is left alone."""
    old = repo / ".softfield" / "sessions" / "2026-01-01-0000.md"
    old.parent.mkdir(parents=True)
    old.write_text("# Session\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "an old report")
    head = git(repo, "rev-parse", "HEAD")
    assert owner.record_verdict(repo, "V\n") is None
    latest = repo / ".softfield" / "var" / "sessions" / "2026-01-02-0000.md"
    latest.parent.mkdir(parents=True)
    latest.write_text("# Session\n")
    assert owner.record_verdict(repo, "V\n") == latest
    assert latest.read_text() == "# Session\n\n## Verdict\n\n```\nV\n```\n"
    assert old.read_text() == "# Session\n"
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain") == ""


def test_a_milestone_with_a_fix_still_to_run_is_not_ready_for_sign_off(repo: Path):
    """bug-65: F290's verdict said ready while its fix f290-09 waited in ready/, and the desk
    listed no sign-off."""
    _review(repo)
    write_task(repo / ".softfield" / "tasks" / "done", "m1-01-thing")
    write_task(repo / ".softfield" / "tasks" / "ready", "m1-09-fix")
    code, text = owner.verdict(repo, "m1", State(), "review round cap (3) reached")
    assert code == 0
    assert text.startswith("⏳ FIXES TO RUN FIRST")
    assert "  • m1-09-fix" in text
    assert "READY FOR SIGN-OFF" not in text and "softfield signoff" not in text
    assert "Pair a phone" not in text  # the steps come with the verdict that says ready


def test_a_decision_for_the_owner_says_what_and_what_next(repo: Path):
    write_task(repo / ".softfield" / "tasks" / "escalated", "m1-02-photos")
    write_task(repo / ".softfield" / "tasks" / "ready", "m1-03-gallery", "[m1-02-photos]")
    blocked = write_task(repo / ".softfield" / "tasks" / "blocked", "m1-04-thing")
    append_footer(blocked, {"result": "blocked", "reason": "2 escalations used"})
    state = State(
        owner={"m1-02-photos": {"adr": ".softfield/adr/14-photos.md", "question": "Keep?"}}
    )
    code, text = owner.verdict(repo, "m1", state, "clean")
    assert code == 2
    assert text.startswith("⚠ NEEDS YOU")
    assert ".softfield/adr/14-photos.md: Keep?" in text
    assert "paused behind it: m1-03-gallery" in text
    assert "m1-04-thing blocked: 2 escalations used" in text
    assert "then rerun  softfield milestone 1" in text


def test_a_review_that_stopped_for_the_owner_needs_you(repo: Path):
    code, text = owner.verdict(repo, "m1", State(), "adr-needed")
    assert code == 2 and "review stopped: adr-needed" in text


def _milestone(repo: Path) -> None:
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "m1.md").write_text(
        "# Milestone 1\n\n> **Status: in review** (2026-09-30). Base: git tag `m1-start`.\n>\n"
        "> **Progress:** all done.\n\n## Outcome\n"
    )
    _review(repo)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs")


def test_signoff_marks_the_milestone_done_and_tags_it(repo: Path):
    _milestone(repo)
    owner.signoff(repo, "m1", TODAY)
    milestone = (repo / ".softfield" / "cards" / "m1.md").read_text()
    assert "> **Status: done.** Signed off by the owner on 2026-10-01." in milestone
    assert "in review" not in milestone
    review = (repo / ".softfield" / "reviews" / "m1.md").read_text()
    assert "- **Status:** done, signed off by the owner on 2026-10-01." in review
    assert git(repo, "tag").split() == ["m1-done"]
    assert git(repo, "log", "-1", "--format=%s").strip() == "M1 signed off"
    assert git(repo, "status", "--porcelain") == ""


def test_signoff_takes_a_planning_room_card_and_a_review_with_no_status_line(repo: Path):
    """2026-10-08: F41 and F55 (a `State:` line, no `Status:`) and F20's review (sheet first,
    no status line) couldn't be signed off."""
    (repo / ".softfield" / "cards").mkdir(parents=True)
    card = repo / ".softfield" / "cards" / "f7-one-queue.md"
    card.write_text(
        "# Milestone F7: one queue\n\n> **State:** ready · **Priority:** 2 · **Area:** factory\n"
        "> Planted by the owner on 2026-10-01.\n\n## Notes\nx\n"
    )
    (repo / ".softfield" / "reviews").mkdir(parents=True)
    review = repo / ".softfield" / "reviews" / "f7-one-queue.md"
    review.write_text("# Review: F7 one queue\n\n## Sign-off sheet\n\n### 1. What changed\n- x\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs")
    owner.signoff(repo, "f7-one-queue", TODAY)
    doc = card.read_text()
    assert doc.startswith(
        "# Milestone F7: one queue\n\n> **State:** done · **Priority:** 2 · **Area:** factory\n"
        "> **Status: done.** Signed off by the owner on 2026-10-01."
    )
    assert "> Planted by the owner on 2026-10-01.\n" in doc
    assert card_docs.card("f7-one-queue", doc) == card_docs.Card("done")
    assert review.read_text().startswith(
        "# Review: F7 one queue\n\n- **Status:** done, signed off by the owner on 2026-10-01.\n"
        "\n## Sign-off sheet\n"
    )
    assert git(repo, "tag").split() == ["f7-one-queue-done"]
    assert git(repo, "status", "--porcelain") == ""
    # F312 D1: the short key, not F7-ONE-QUEUE, and no "by the owner" (the author says who)
    assert git(repo, "log", "-1", "--format=%s").strip() == "F7 signed off"


@pytest.mark.parametrize(
    ("header", "signed"),
    [
        (
            "> **State:** building · **Priority:** 2 · **Area:** factory · **Reserve:** yes",
            "> **State:** done · **Priority:** 2 · **Area:** factory",
        ),
        (
            "> **State:** building · **Priority:** 2 · **Area:** factory · **Fast lane:** yes",
            "> **State:** done · **Priority:** 2 · **Area:** factory",
        ),
        (  # a field after the mark keeps its " · "
            "> **State:** building · **Fast lane:** yes · **Area:** factory",
            "> **State:** done · **Area:** factory",
        ),
    ],
)
def test_a_card_signed_off_drops_its_reserve_mark(repo: Path, header: str, signed: str):
    """F172 D5: the mark ends with the work."""
    (repo / ".softfield" / "cards").mkdir(parents=True)
    card = repo / ".softfield" / "cards" / "f7-one-queue.md"
    card.write_text(
        f"# Milestone F7: one queue\n\n{header}\n"
        "> Planted by the owner on 2026-10-01.\n\n## Notes\n**Reserve:** stays here\n"
    )
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs")
    owner.signoff(repo, "f7-one-queue", TODAY)
    doc = card.read_text()
    assert doc.startswith(
        f"# Milestone F7: one queue\n\n{signed}\n"
        "> **Status: done.** Signed off by the owner on 2026-10-01."
    )
    assert "## Notes\n**Reserve:** stays here\n" in doc  # the header's only
    assert not card_docs.card("f7-one-queue", doc).reserve


def test_a_refused_signoff_writes_nothing(repo: Path):
    (repo / ".softfield" / "cards").mkdir(parents=True)
    card = repo / ".softfield" / "cards" / "f7-one-queue.md"
    card.write_text("# Milestone F7: one queue\n\nNo header at all.\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs")
    with pytest.raises(owner.OwnerError, match="no status line"):
        owner.signoff(repo, "f7-one-queue", TODAY)
    assert git(repo, "status", "--porcelain") == ""


def test_signoff_refuses_while_work_is_left(repo: Path):
    _milestone(repo)
    write_task(repo / ".softfield" / "tasks" / "escalated", "m1-02-photos")
    with pytest.raises(owner.OwnerError, match="m1-02-photos"):
        owner.signoff(repo, "m1", TODAY)
    owner.signoff(repo, "m1", TODAY, force=True)
    assert git(repo, "tag").split() == ["m1-done"]


def _in_milestone(path: Path, milestone: str) -> Path:
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("milestone: 1\n", f"milestone: {milestone}\n", 1))
    return path


def test_signoff_counts_a_ticket_for_the_milestone_its_frontmatter_names(repo: Path):
    """f3-08-field-cards moved to F5 keeps its id: it blocks F5's sign-off, not F3's."""
    for key in ("f3-factory-line", "f5"):
        (repo / ".softfield" / "cards").mkdir(parents=True, exist_ok=True)
        (repo / ".softfield" / "cards" / f"{key}.md").write_text(
            f"# {key}\n\n> **Status: in review** (2026-10-04).\n"
        )
    _in_milestone(
        write_task(repo / ".softfield" / "tasks" / "ready", "f3-08-field-cards"), "f5-board"
    )
    _in_milestone(write_task(repo / ".softfield" / "tasks" / "blocked", "f9-01-rehomed"), "f3")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs")
    with pytest.raises(owner.OwnerError, match="f9-01-rehomed") as raised:
        owner.signoff(repo, "f3-factory-line", TODAY)
    assert "f3-08-field-cards" not in str(raised.value)
    with pytest.raises(owner.OwnerError, match=r"f3-08-field-cards \(ready\)"):
        owner.signoff(repo, "f5", TODAY)
    (repo / ".softfield" / "tasks" / "blocked" / "f9-01-rehomed.md").unlink()
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "re-homed")
    owner.signoff(repo, "f3-factory-line", TODAY)
    assert git(repo, "tag").split() == ["f3-factory-line-done"]


def test_accept_and_reject_set_an_adrs_status(repo: Path):
    adr = repo / ".softfield" / "adr" / "14-photos.md"
    adr.parent.mkdir(parents=True)
    adr.write_text("# ADR 14\n\n- **Status:** Proposed (to explore)\n- **Date:** x\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "adr")
    owner.decide_adr(repo, 14, "Accepted", TODAY)
    assert "- **Status:** Accepted (by the owner, 2026-10-01)\n" in adr.read_text()
    assert git(repo, "log", "-1", "--format=%s").strip() == "ADR 14 accepted"  # F312 D1
    owner.decide_adr(repo, 14, "Rejected", TODAY)
    assert "- **Status:** Rejected (by the owner, 2026-10-01)\n" in adr.read_text()
    assert git(repo, "log", "-1", "--format=%s").strip() == "ADR 14 rejected"
    with pytest.raises(owner.OwnerError, match="ADR 15"):
        owner.decide_adr(repo, 15, "Accepted", TODAY)


# --- owner items in the metrics database (f1 D8) -------------------------------------------


def _db(repo: Path) -> Path:
    """The test database, with the project registered: the owner's commands write only to a
    registered project (F236 D3)."""
    path = repo / "var" / "factory-metrics.sqlite"  # never the real one
    conn = metrics.open_db(path)
    try:
        metrics.upsert_project(conn, project_name(repo), repo=str(repo))
    finally:
        conn.close()
    return path


def test_the_owners_commands_write_nothing_for_a_project_without_a_row(repo: Path):
    """F236 D3: `softfield accept 0` while a project is being set up creates no row."""
    adr = repo / ".softfield" / "adr" / "00-initial.md"
    adr.parent.mkdir(parents=True)
    adr.write_text("# ADR 00\n\n- **Status:** Proposed\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "adr")
    path = repo / "var" / "factory-metrics.sqlite"
    owner.decide_adr(repo, 0, "Accepted", TODAY, db=path)
    assert "Accepted" in adr.read_text()
    assert git(repo, "log", "-1", "--format=%s").strip() == "ADR 0 accepted"
    conn = metrics.open_db(path)
    try:
        assert conn.execute("SELECT count(*) FROM projects").fetchone()[0] == 0
    finally:
        conn.close()


def _items(repo: Path) -> dict[tuple[str, str], dict[str, object]]:
    conn = sqlite3.connect(_db(repo))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute("SELECT * FROM owner_items ORDER BY id").fetchall()
        return {(r["kind"], r["subject"]): dict(r) for r in rows}
    finally:
        conn.close()


def _open(repo: Path) -> dict[tuple[str, str], dict[str, object]]:
    return {k: v for k, v in _items(repo).items() if v["resolved"] is None}


def _needs_you(repo: Path) -> State:
    write_task(repo / ".softfield" / "tasks" / "escalated", "m1-02-photos")
    write_task(repo / ".softfield" / "tasks" / "escalated", "m1-05-other")
    blocked = write_task(repo / ".softfield" / "tasks" / "blocked", "m1-04-thing")
    append_footer(blocked, {"result": "blocked", "reason": "2 escalations used"})
    return State(
        owner={"m1-02-photos": {"adr": ".softfield/adr/14-photos.md", "question": "Keep?"}}
    )


def test_the_verdicts_items_are_open_owner_items_with_a_command(repo: Path):
    state = _needs_you(repo)
    owner.verdict(repo, "m1", state, "adr-needed", db=_db(repo))
    items = _open(repo)
    assert set(items) == {
        ("adr", ".softfield/adr/14-photos.md"),
        ("escalated", "m1-05-other"),
        ("blocked", "m1-04-thing"),
        ("review-stop", "m1"),
    }
    adr = items[("adr", ".softfield/adr/14-photos.md")]
    assert adr["text"] == "Keep?" and adr["command"] == "softfield accept 14"
    blocked = items[("blocked", "m1-04-thing")]
    assert "2 escalations used" in str(blocked["text"])
    assert blocked["command"] == ""  # the desk's buttons answer it (F106 D3)
    assert items[("review-stop", "m1")]["text"] == "adr-needed"
    assert all(item["created"] for item in items.values())
    assert [row["name"] for row in _projects(repo)] == [repo.name]


def test_the_verdicts_blocked_item_says_what_block_said(repo: Path):
    """F106 D1: a rerun's verdict doesn't change the item ``block`` stored, nor its count."""
    state = _needs_you(repo)
    write_task(repo / ".softfield" / "tasks" / "ready", "m1-06-after", "[m1-04-thing]")
    owner.verdict(repo, "m1", state, "adr-needed", db=_db(repo))
    said = ticket_checks.blocked_text("m1-04-thing", "2 escalations used", 1)
    assert _open(repo)[("blocked", "m1-04-thing")]["text"] == said
    assert said == "m1-04-thing blocked: 2 escalations used · 1 ticket waits behind it"


def test_the_verdicts_blocked_item_keeps_the_jobs_words(repo: Path):
    """F457 D2: read back from the footer, as ``block`` wrote them."""
    blocked = write_task(repo / ".softfield" / "tasks" / "blocked", "m1-04-thing")
    footer: dict[str, object] = {"result": "blocked", "reason": "changed nothing"}
    append_footer(blocked, {**footer, "said": "No hook: it can't run."})
    write_task(repo / ".softfield" / "tasks" / "ready", "m1-06-after", "[m1-04-thing]")
    owner.verdict(repo, "m1", State(), "clean", db=_db(repo))
    assert _open(repo)[("blocked", "m1-04-thing")]["text"] == (
        "m1-04-thing blocked: changed nothing · 1 ticket waits behind it\nNo hook: it can't run."
    )


RESERVE_TEXT = (
    "m1-03-lead waits for Claude's reserve (21% of the week left, resets Mon 5 Oct 16:00):"
    " rerun and answer y to use it"
)


def _reserve(text: str = RESERVE_TEXT) -> State:
    """A lead ticket parked at the reserve with no answer (ADR 15 item 5)."""
    entry = {"kind": "reserve", "resets_at": "2026-10-05T16:00:00+00:00", "text": text}
    return State(parked={"m1-03-lead": entry, "m2-01-lead": {**entry, "text": "later"}})


def test_a_ticket_waiting_for_the_reserve_needs_you_until_a_rerun_runs_it(repo: Path):
    write_task(repo / ".softfield" / "tasks" / "ready", "m1-03-lead")
    code, text = owner.verdict(repo, "m1", _reserve(), "tickets paused: m1-03-lead", db=_db(repo))
    assert code == 2 and f"  • {RESERVE_TEXT}" in text
    assert "later" not in text  # another milestone's
    item = _open(repo)[("reserve", "m1-03-lead")]
    assert (item["text"], item["command"]) == (RESERVE_TEXT, "softfield milestone 1")
    owner.verdict(repo, "m1", State(), "clean", db=_db(repo))
    assert ("reserve", "m1-03-lead") not in _open(repo)


def test_a_rerun_resolves_the_milestones_rerun_items_at_once(repo: Path):
    """f1-51: the owner reran as asked; the items went only at the next verdict, and runs
    restarted before reaching one (2026-10-01)."""
    state = _needs_you(repo)
    state.parked = _reserve().parked
    _in_milestone(write_task(repo / ".softfield" / "tasks" / "escalated", "m2-01-later"), "2")
    owner.verdict(repo, "m1", state, "adr-needed", db=_db(repo))
    owner.verdict(repo, "m2", State(), "clean", db=_db(repo))
    assert ("reserve", "m1-03-lead") in _open(repo)

    owner.rerun_started(repo, "m1", db=_db(repo))
    assert set(_open(repo)) == {
        ("adr", ".softfield/adr/14-photos.md"),  # an ADR is the owner's to accept, not a rerun's
        ("escalated", "m2-01-later"),  # another milestone's
    }
    assert _items(repo)[("review-stop", "m1")]["resolved"]

    owner.verdict(repo, "m1", state, "adr-needed", db=_db(repo))  # what still applies reopens
    assert ("blocked", "m1-04-thing") in _open(repo)


def _projects(repo: Path) -> list[sqlite3.Row]:
    conn = sqlite3.connect(_db(repo))
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute("SELECT * FROM projects").fetchall()
    finally:
        conn.close()


def test_the_same_verdict_twice_leaves_the_same_rows(repo: Path):
    state = _needs_you(repo)
    owner.verdict(repo, "m1", state, "clean", db=_db(repo))
    first = _items(repo)
    owner.verdict(repo, "m1", state, "clean", db=_db(repo))
    assert _items(repo) == first


def test_a_rerun_that_clears_a_blocked_ticket_resolves_its_item(repo: Path):
    state = _needs_you(repo)
    owner.verdict(repo, "m1", state, "clean", db=_db(repo))
    (repo / ".softfield" / "tasks" / "blocked" / "m1-04-thing.md").unlink()
    write_task(repo / ".softfield" / "tasks" / "done", "m1-04-thing")
    write_task(
        repo / ".softfield" / "tasks" / "escalated", "m2-01-later"
    )  # another milestone's: untouched
    owner.verdict(repo, "m2", State(), "clean", db=_db(repo))
    assert ("blocked", "m1-04-thing") in _open(repo)
    owner.verdict(repo, "m1", state, "clean", db=_db(repo))
    assert ("blocked", "m1-04-thing") not in _open(repo)
    assert _items(repo)[("blocked", "m1-04-thing")]["resolved"]
    assert ("escalated", "m2-01-later") in _open(repo)


def test_sign_off_waiting_is_an_item_that_signoff_resolves(repo: Path):
    _milestone(repo)
    code, _ = owner.verdict(repo, "m1", State(), "clean", db=_db(repo))
    assert code == 0
    item = _open(repo)[("signoff", "m1")]
    assert item["command"] == "softfield signoff 1"
    assert "1. Pair a phone." in str(item["text"]) and "2. Send." in str(item["text"])
    owner.signoff(repo, "m1", TODAY, db=_db(repo))
    assert _open(repo) == {}
    conn = sqlite3.connect(_db(repo))
    try:
        status, ended = conn.execute("SELECT status, ended FROM milestones").fetchone()
    finally:
        conn.close()
    assert status == "done" and ended


def test_signoff_resolves_every_item_of_its_milestone(repo: Path):
    """2026-10-04: F3's review stopped for ADR 21; the owner accepted it and signed F3 off,
    and "review-stop f3" still asked for them on the Overview."""
    _milestone(repo)
    owner.verdict(repo, "m1", State(), "adr-needed", db=_db(repo))
    assert ("review-stop", "m1") in _open(repo)
    owner.signoff(repo, "m1", TODAY, db=_db(repo))
    assert _open(repo) == {}


def test_a_second_signoff_settles_and_changes_nothing(repo: Path):
    """F186 D2: F142's second sign-off failed on a doc already done."""
    _milestone(repo)
    owner.signoff(repo, "m1", TODAY, db=_db(repo))
    head = git(repo, "rev-parse", "HEAD")
    doc = (repo / ".softfield" / "cards" / "m1.md").read_text()
    owner.verdict(repo, "m1", State(), "clean", db=_db(repo))  # a late verdict reopens it
    assert ("signoff", "m1") in _open(repo)
    owner.signoff(repo, "m1", date(2026, 10, 9), db=_db(repo))
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "tag").split() == ["m1-done"]
    assert (repo / ".softfield" / "cards" / "m1.md").read_text() == doc
    assert _open(repo) == {}


def _milestone_row(repo: Path, key: str) -> sqlite3.Row:
    conn = metrics.open_db(_db(repo))
    try:
        row: sqlite3.Row = conn.execute("SELECT * FROM milestones WHERE key = ?", (key,)).fetchone()
    finally:
        conn.close()
    return row


def test_a_second_signoff_keeps_when_it_ended_and_takes_a_new_score(repo: Path):
    """F186: settling moved F142's end by a week in the reports, and dropped a score given."""
    _milestone(repo)
    owner.signoff(repo, "m1", TODAY, db=_db(repo), score=7)
    first = _milestone_row(repo, "m1")["ended"]
    owner.signoff(repo, "m1", TODAY, db=_db(repo))  # no score: the first one stays
    row = _milestone_row(repo, "m1")
    assert (row["status"], row["ended"], row["owner_score"]) == ("done", first, 7)
    owner.signoff(repo, "m1", TODAY, db=_db(repo), score=9)
    row = _milestone_row(repo, "m1")
    assert (row["ended"], row["owner_score"]) == (first, 9)


def test_settling_a_sign_off_the_database_missed_still_ends_it(repo: Path):
    """F186: the first sign-off goes on without the database; a done row with no end would leave
    the reports, and the board's latest cards."""
    _milestone(repo)
    owner.signoff(repo, "m1", TODAY)  # the tag and the doc, but nothing in the database
    owner.signoff(repo, "m1", TODAY, db=_db(repo))
    row = _milestone_row(repo, "m1")
    assert row["status"] == "done"
    assert row["ended"]


def test_heal_resolves_items_of_a_signed_off_milestone_only(repo: Path):
    """F186 D3: an item reopened after the sign-off clears; an unsigned milestone's stays."""
    _milestone(repo)
    owner.signoff(repo, "m1", TODAY, db=_db(repo))
    owner.verdict(repo, "m1", State(), "clean", db=_db(repo))
    owner.verdict(repo, "m2", State(), "adr-needed", db=_db(repo))
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, project_name(repo), repo=str(repo))
        owner.heal_signed_off(repo, conn, project)
    finally:
        conn.close()
    assert ("signoff", "m1") not in _open(repo)
    assert ("review-stop", "m2") in _open(repo)


def test_signoff_stores_the_sign_off_sheet_as_signed(repo: Path):
    """The dashboard shows the sheet the owner signed, wherever the review was written."""
    _milestone(repo)
    owner.signoff(repo, "m1", TODAY, db=_db(repo))
    conn = sqlite3.connect(_db(repo))
    try:
        (sheet,) = conn.execute("SELECT signoff FROM milestones").fetchone()
    finally:
        conn.close()
    assert json.loads(sheet) == {"how_to_test": "1. Pair a phone.\n2. Send.", "later": "- nothing"}


def _owner_score(repo: Path) -> object:
    conn = sqlite3.connect(_db(repo))
    try:
        return conn.execute("SELECT owner_score FROM milestones").fetchone()[0]
    finally:
        conn.close()


def test_signoff_stores_the_owners_score(repo: Path):
    """ADR 14 item 14: how the result felt on the devices, 1 to 10."""
    _milestone(repo)
    owner.signoff(repo, "m1", TODAY, db=_db(repo), score=7)
    assert _owner_score(repo) == 7


def test_signoff_without_a_score_leaves_it_empty(repo: Path):
    _milestone(repo)
    owner.signoff(repo, "m1", TODAY, db=_db(repo))
    assert _owner_score(repo) is None


@pytest.mark.parametrize("score", [0, 11])
def test_signoff_refuses_a_score_out_of_range_before_changing_anything(repo: Path, score: int):
    _milestone(repo)
    path = repo / "var" / "factory-metrics.sqlite"  # not `_db`, which makes the file
    with pytest.raises(owner.OwnerError, match="1 to 10"):
        owner.signoff(repo, "m1", TODAY, db=path, score=score)
    assert git(repo, "tag") == "" and git(repo, "status", "--porcelain") == ""
    assert not path.exists()


def test_the_verdict_is_on_the_milestone_row(repo: Path):
    _needs_you(repo)
    owner.verdict(repo, "m1", State(), "clean", db=_db(repo))
    conn = sqlite3.connect(_db(repo))
    try:
        assert conn.execute("SELECT key, verdict FROM milestones").fetchall() == [
            ("m1", "needs you")
        ]
    finally:
        conn.close()


def _adr(repo: Path, name: str, status: str = "Proposed") -> Path:
    adr = repo / ".softfield" / "adr" / name
    adr.parent.mkdir(parents=True, exist_ok=True)
    adr.write_text(f"# ADR\n\n- **Status:** {status}\n- **Date:** x\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", name)
    return adr


def test_a_shared_number_accepts_the_one_still_proposed(repo: Path):
    decided = _adr(repo, "39-a.md", "Accepted (by the owner, 2026-09-01)")
    undecided = _adr(repo, "39-b.md")
    assert owner.decide_adr(repo, 39, "Accepted", TODAY) == undecided
    assert "Accepted (by the owner, 2026-10-01)" in undecided.read_text()
    assert "2026-09-01" in decided.read_text()


def test_a_shared_number_with_two_undecided_refuses_to_guess(repo: Path):
    first = _adr(repo, "39-a.md")
    second = _adr(repo, "39-b.md")
    with pytest.raises(owner.OwnerError, match=r"39-a\.md, 39-b\.md"):
        owner.decide_adr(repo, 39, "Accepted", TODAY)
    assert "Proposed" in first.read_text() and "Proposed" in second.read_text()


def test_decide_adr_takes_the_exact_file_when_told(repo: Path):
    first = _adr(repo, "39-a.md")
    second = _adr(repo, "39-b.md")
    assert owner.decide_adr(repo, 39, "Accepted", TODAY, path=second) == second
    assert "Proposed" in first.read_text() and "Accepted" in second.read_text()


def test_accept_and_reject_resolve_the_adrs_item(repo: Path):
    adr = repo / ".softfield" / "adr" / "14-photos.md"
    adr.parent.mkdir(parents=True)
    adr.write_text("# ADR 14\n\n- **Status:** Proposed\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "adr")
    owner.verdict(repo, "m1", _needs_you(repo), "clean", db=_db(repo))
    owner.decide_adr(repo, 14, "Accepted", TODAY, db=_db(repo))
    assert ("adr", ".softfield/adr/14-photos.md") not in _open(repo)
    assert ("blocked", "m1-04-thing") in _open(repo)


def test_a_database_that_cant_be_opened_leaves_the_owners_commands_working(repo: Path, capsys):
    (repo / "var").mkdir()
    (repo / "var" / "a-file").write_text("")
    code, _ = owner.verdict(repo, "m1", State(), "adr-needed", db=repo / "var" / "a-file" / "x")
    assert code == 2
    assert "metrics database" in capsys.readouterr().err


def test_a_factory_milestone_uses_its_key_everywhere(repo: Path):
    """f1's tickets, docs, commands and tag are named f1, not m1 (the f1 plan)."""
    write_task(
        repo / ".softfield" / "tasks" / "escalated", "m1-02-photos"
    )  # another milestone's: not f1's
    blocked = _in_milestone(
        write_task(repo / ".softfield" / "tasks" / "blocked", "f1-02-report"), "f1"
    )
    append_footer(blocked, {"result": "blocked", "reason": "check-all failed"})
    code, text = owner.verdict(repo, "f1", State(), "clean")
    assert code == 2 and "f1-02-report blocked" in text and "m1-02-photos" not in text
    assert "softfield milestone f1" in text
    blocked.unlink()
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f1.md").write_text(
        "# Factory 1\n\n> **Status: in review** (2026-10-01).\n"
    )
    (repo / ".softfield" / "reviews").mkdir(parents=True)
    (repo / ".softfield" / "reviews" / "f1.md").write_text("# F1\n\n- **Status:** review done.\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs")
    code, text = owner.verdict(repo, "f1", State(), "clean")
    assert code == 0 and "Review: .softfield/reviews/f1.md" in text
    assert text.rstrip().endswith("softfield signoff f1")
    owner.signoff(repo, "f1", TODAY, force=True)
    assert "git tag `f1-start`" in (repo / ".softfield" / "cards" / "f1.md").read_text()
    assert git(repo, "tag").split() == ["f1-done"]
    assert git(repo, "log", "-1", "--format=%s").strip() == "F1 signed off"


def test_a_named_milestone_finds_its_short_tickets_and_its_docs(repo: Path):
    """ADR 16 item 6: f3-factory-line's tickets are f3-01-…; its docs use the full key."""
    write_task(repo / ".softfield" / "tasks" / "escalated", "f30-02-other")  # f30's, not f3's
    blocked = _in_milestone(
        write_task(repo / ".softfield" / "tasks" / "blocked", "f3-02-report"), "f3"
    )
    append_footer(blocked, {"result": "blocked", "reason": "check-all failed"})
    state = State(parked={"f3-03-wait": {"kind": "reserve", "text": "f3-03 waits"}})
    code, text = owner.verdict(repo, "f3-factory-line", state, "clean")
    assert code == 2 and "f3-02-report blocked" in text and "f30-02-other" not in text
    assert "f3-03 waits" in text
    assert "softfield milestone f3-factory-line" in text
    with pytest.raises(owner.OwnerError, match="f3-02-report"):
        owner.signoff(repo, "f3-factory-line", TODAY)
    blocked.unlink()
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f3-factory-line.md").write_text(
        "# Factory 3\n\n> **Status: in review** (2026-10-01).\n"
    )
    (repo / ".softfield" / "reviews").mkdir(parents=True)
    (repo / ".softfield" / "reviews" / "f3-factory-line.md").write_text(
        "# F3\n\n- **Status:** review done.\n"
    )
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs")
    code, text = owner.verdict(repo, "f3-factory-line", State(), "clean")
    assert code == 0 and "Review: .softfield/reviews/f3-factory-line.md" in text
    owner.signoff(repo, "f3-factory-line", TODAY, force=True)
    doc = (repo / ".softfield" / "cards" / "f3-factory-line.md").read_text()
    assert "git tag `f3-factory-line-start`" in doc
    assert "[`.softfield/reviews/f3-factory-line.md`](../reviews/f3-factory-line.md)" in doc
    assert "signed off" in (repo / ".softfield" / "reviews" / "f3-factory-line.md").read_text()
    assert git(repo, "tag").split() == ["f3-factory-line-done"]


def test_a_rerun_of_a_named_milestone_clears_its_short_tickets_items(repo: Path):
    cleared = owner._cleared_by_rerun(repo, "f3-factory-line")
    assert cleared("blocked", "f3-02-report") and cleared("review-stop", "f3-factory-line")
    assert not cleared("blocked", "f30-02-other") and not cleared("review-stop", "f3")


def test_the_verdict_lists_a_rehomed_ticket_under_the_milestone_it_names(repo: Path):
    """f7 review: f3-25 re-homed to F9 keeps its id, so F9's verdict and rerun own it."""
    blocked = _in_milestone(
        write_task(repo / ".softfield" / "tasks" / "blocked", "f3-25-rehomed"), "f9"
    )
    append_footer(blocked, {"result": "blocked", "reason": "check-all failed"})
    _in_milestone(write_task(repo / ".softfield" / "tasks" / "ready", "f3-26-waits"), "f9")
    state = State(parked={"f3-26-waits": {"kind": "reserve", "text": "f3-26 waits"}})
    _, text = owner.verdict(repo, "f3-factory-line", state, "clean")
    assert "f3-25" not in text and "f3-26" not in text
    code, text = owner.verdict(repo, "f9", state, "clean")
    assert code == 2 and "f3-25-rehomed blocked" in text and "f3-26 waits" in text
    assert owner._cleared_by_rerun(repo, "f9")("blocked", "f3-25-rehomed")
    assert not owner._cleared_by_rerun(repo, "f3")("blocked", "f3-25-rehomed")


def test_a_named_milestone_keeps_its_short_key_docs(repo: Path):
    """f2 was planned before named keys: its docs stay .softfield/cards/f2.md."""
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f2.md").write_text("# F2\n\n> **Status: in review**.\n")
    (repo / ".softfield" / "reviews").mkdir(parents=True)
    (repo / ".softfield" / "reviews" / "f2.md").write_text("# F2\n\n- **Status:** review done.\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs")
    code, text = owner.verdict(repo, "f2-cloud-first", State(), "clean")
    assert code == 0 and "Review: .softfield/reviews/f2.md" in text
    owner.signoff(repo, "f2-cloud-first", TODAY)
    assert "Signed off" in (repo / ".softfield" / "cards" / "f2.md").read_text()


def test_signoff_leaves_another_milestones_ticket_item_alone(repo: Path):
    """2026-10-06: F7's sign-off met "reserve f8-03-support-jobs-queued", read the ticket id
    as a milestone key, and the failure rolled back F7's done row."""
    _milestone(repo)
    _in_milestone(write_task(repo / ".softfield" / "tasks" / "ready", "m2-01-lead"), "2")
    owner.verdict(repo, "m2", _reserve(), "tickets paused: m2-01-lead", db=_db(repo))
    assert ("reserve", "m2-01-lead") in _open(repo)
    owner.signoff(repo, "m1", TODAY, db=_db(repo))
    assert set(_open(repo)) == {("reserve", "m2-01-lead"), ("review-stop", "m2")}  # m2's
    conn = sqlite3.connect(_db(repo))
    try:
        (status,) = conn.execute("SELECT status FROM milestones WHERE key = 'm1'").fetchone()
    finally:
        conn.close()
    assert status == "done"
