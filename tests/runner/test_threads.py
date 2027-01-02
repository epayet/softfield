"""What the owner's requests do to a card's thread: messages, sending back, star, archive and
settling."""

import json
from datetime import timedelta, timezone
from pathlib import Path
from typing import Any

import pytest

from runner import dispatch, metrics, planner, requests, threads
from tests.runner.conftest import git, write_task
from tests.runner.test_owner import _milestone
from tests.runner.test_planner import SEED_2, _f6, _seeded, _talked_about, _thread_row
from tests.runner.test_requests import (
    DUPLICATE,
    KEPT,
    LATER_TIME,
    LOG,
    MERGE,
    NOW,
    PNG,
    _apply,
    _archived,
    _ask,
    _ask_with_files,
    _db,
    _duplicates,
    _item,
    _items,
    _merged_away,
    _message,
    _owner_files,
    _owner_said,
    _queued,
    _reply,
    _request,
    _say,
    _starred,
    _thread,
    _why,
)


def test_requests_read_once_are_one_projects_and_answer_as_a_fresh_read(tmp_path):
    """F324 D4: ``read_asked`` holds one project's requests, never another's, each with its time
    parsed; ``_latest`` handed them answers as when it reads them itself."""
    conn = metrics.open_db(tmp_path / "factory-metrics.sqlite")
    mine = metrics.upsert_project(conn, "coucou")
    theirs = metrics.upsert_project(conn, "other")
    early, later = NOW - timedelta(hours=2), NOW
    metrics.add_request(conn, mine, "approve_plan", "f6", None, early.isoformat())
    asked = metrics.add_request(conn, mine, "approve_plan", "f6", None, later.isoformat())
    metrics.add_request(conn, theirs, "reject", "f6/plan", None, later.isoformat())
    thread = metrics.planner_thread(conn, mine, "f6", early.isoformat())["id"]
    at = (NOW - timedelta(hours=1)).isoformat()
    plan = {"id": "plan", "kind": "plan"}
    metrics.add_planner_message(conn, thread, "lead", at, "Here.", proposals=[plan])

    read = threads.read_asked(conn, mine)
    assert [(when, row["project_id"]) for when, row in read] == [(early, mine), (later, mine)]
    listed, since = threads._latest(conn, mine, thread, read)
    assert [row["id"] for row in since] == [asked]
    fresh = threads._latest(conn, mine, thread)
    assert (listed, [row["id"] for row in since]) == (fresh[0], [row["id"] for row in fresh[1]])
    conn.close()


def test_two_messages_on_one_thread_make_two_planner_rows_each_with_its_reason(repo):
    """ADR 22 item 1: one open row per kind and subject, so each message has its own."""
    first = _ask(repo, "plan_message", "f7", _message("Why one queue?"))
    second = _ask(repo, "plan_message", "f7-one-queue", _message("And the switches?"))
    general = _ask(repo, "plan_message", "general", _message("An idea."))
    assert _apply(repo) == [
        "plan_message f7: queued for the lead",
        "plan_message f7-one-queue: queued for the lead",
        "plan_message general: queued for the lead",
    ]
    assert _queued(repo) == [
        ("planner", f"f7#{first}", "your message on F7", None),
        ("planner", f"f7#{second}", "your message on F7", None),
        ("planner", f"general#{general}", "your message on the general thread", None),
    ]
    assert _request(repo, first) == (NOW.isoformat(), "queued for the lead")
    assert [(m["author"], m["text"]) for m in _thread(repo, "f7")] == [
        ("owner", "Why one queue?"),
        ("owner", "And the switches?"),
    ]
    assert _apply(repo) == []  # finished once: no second row


def test_a_message_on_a_project_being_set_up_queues_its_setup_not_a_planner(repo):
    """F122 D3, ADR 48 item 5: while a project started from the Projects page is set up, the
    owner's answer on its thread is another round of its setup; once it runs, a planner's."""
    first = _ask(repo, "plan_message", "m1", _message("Use SQLite."))
    conn = metrics.open_db(_db(repo))
    try:
        metrics.set_project_paused(conn, repo.name, metrics.SETTING_UP)
    finally:
        conn.close()
    assert _apply(repo) == ["plan_message m1: queued for the lead"]
    conn = metrics.open_db(_db(repo))
    try:
        metrics.set_project_paused(conn, repo.name, None)
    finally:
        conn.close()
    second = _ask(repo, "plan_message", "m1", _message("Plan it."))
    _apply(repo)
    assert _queued(repo) == [
        (dispatch.SETUP, f"m1#{first}", "your message on M1", None),
        ("planner", f"m1#{second}", "your message on M1", None),
    ]
    assert [(m["author"], m["text"]) for m in _thread(repo, "m1")] == [
        ("owner", "Use SQLite."),
        ("owner", "Plan it."),
    ]


def test_a_message_on_another_card_of_a_project_being_set_up_waits_for_a_planner(repo):
    """bug-66: only M1's thread talks to the setup (ADR 48 item 5); a message on another card
    or the general thread is a planner's, which the runner holds until the project joins the
    factory (`loop.py` gives a project being set up nothing but its setup rows)."""
    other = _ask(repo, "plan_message", "f2", _message("Also a dark mode."))
    general = _ask(repo, "plan_message", "general", _message("And later?"))
    first = _ask(repo, "plan_message", "m1", _message("Use SQLite."))
    conn = metrics.open_db(_db(repo))
    try:
        metrics.set_project_paused(conn, repo.name, metrics.SETTING_UP)
    finally:
        conn.close()
    _apply(repo)
    assert _queued(repo) == [
        ("planner", f"f2#{other}", "your message on F2", None),
        ("planner", f"general#{general}", "your message on the general thread", None),
        (dispatch.SETUP, f"m1#{first}", "your message on M1", None),
    ]
    assert [(m["author"], m["text"]) for m in _thread(repo, "f2")] == [
        ("owner", "Also a dark mode.")
    ]


def test_a_setting_up_projects_own_series_is_the_card_that_talks_to_its_setup(repo):
    """F133 D3: with `series = "b"` the setup listens on B1, and M1 is a card like another."""
    toml = repo / ".softfield" / "project.toml"
    toml.write_text('[project]\nseries = "b"\n\n' + toml.read_text())
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "series b")
    other = _ask(repo, "plan_message", "m1", _message("Also a dark mode."))
    first = _ask(repo, "plan_message", "b1", _message("Use SQLite."))
    conn = metrics.open_db(_db(repo))
    try:
        metrics.set_project_paused(conn, repo.name, metrics.SETTING_UP)
    finally:
        conn.close()
    _apply(repo)
    assert _queued(repo) == [
        ("planner", f"m1#{other}", "your message on M1", None),
        (dispatch.SETUP, f"b1#{first}", "your message on B1", None),
    ]


def test_a_messages_comments_are_kept_with_it_by_point(repo):
    _ask(repo, "plan_message", "f7", _message("Agreed otherwise.", p2="Why first?"))
    _apply(repo)
    [message] = _thread(repo, "f7")
    assert json.loads(str(message["points"])) == [{"n": 2, "comment": "Why first?"}]


def test_sending_answers_on_a_thread_resolves_its_planning_item(repo):
    """ADR 20 item 9: the lead's reply waits for the owner until they answer on that thread."""
    _item(repo, "planning", "f7")
    _item(repo, "planning", "f8")
    _ask(repo, "plan_message", "f7", _message("Thanks."))
    _apply(repo)
    assert {(kind, subject, open_) for kind, subject, _, open_ in _items(repo)} == {
        ("planning", "f7", False),
        ("planning", "f8", True),
    }


@pytest.mark.parametrize(
    ("subject", "value", "error"),
    [
        ("../x", _message("Hi."), "a thread is a card's key or general, not '../x'"),
        (None, _message("Hi."), "a thread is a card's key or general, not None"),
        ("f7", "Hi.", "a message is JSON with its text and comments"),
        ("general", _message(""), "a message has words or comments"),
    ],
)
def test_a_message_the_runner_cant_read_is_finished_with_why_and_queues_nothing(
    repo, subject, value, error
):
    asked = _ask(repo, "plan_message", subject, value)
    _apply(repo)
    assert _request(repo, asked) == (NOW.isoformat(), error)
    assert _queued(repo) == []


def test_an_empty_first_message_on_a_card_asks_the_lead_to_plan_it(repo):
    """The owner, 2026-10-15: the box says the lead reads the card too, so an empty Send on a
    card's new thread was meant as "plan it", not refused. Later, empty is refused again."""
    first = _ask(repo, "plan_message", "f7", _message("  "))
    assert _apply(repo) == ["plan_message f7: queued for the lead"]
    assert _queued(repo) == [("planner", f"f7#{first}", "your message on F7", None)]
    assert [(m["author"], m["text"]) for m in _thread(repo, "f7")] == [("owner", "Plan this card.")]
    conn = metrics.open_db(_db(repo))  # the planner job reads the same words
    try:
        assert (
            json.loads(
                conn.execute("SELECT value FROM owner_requests WHERE id = ?", (first,)).fetchone()[
                    "value"
                ]
            )["text"]
            == "Plan this card."
        )
    finally:
        conn.close()
    again = _ask(repo, "plan_message", "f7", _message(""))
    _apply(repo)
    assert _request(repo, again) == (NOW.isoformat(), "a message has words or comments")


@pytest.mark.parametrize(("thread", "folder"), [("f7-one-queue", "f7"), ("general", "general")])
def test_a_messages_files_go_to_its_threads_folder_and_the_backup_and_commit_nothing(
    repo, tmp_path_factory, thread, folder
):
    """F268 D5, ADR 49 item 3."""
    backup = tmp_path_factory.mktemp("Dropbox")
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask_with_files(repo, "plan_message", thread, {"text": "Look.", "comments": {}})
    assert _apply(repo, backup=backup) == [f"plan_message {thread}: queued for the lead"]
    names = [f"{asked}-1-shot.png", f"{asked}-2-run.log"]
    for kept in (repo / ".softfield/var/files" / folder, backup / "files" / repo.name):
        assert sorted(p.name for p in kept.iterdir()) == names
        assert [(kept / name).read_bytes() for name in names] == [PNG, LOG]
    paths = [f".softfield/var/files/{folder}/{name}" for name in names]
    assert _owner_files(repo, asked) == [(path, None) for path in paths]
    assert _owner_said(repo, folder) == ["Look."]
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""


def test_a_messages_files_without_a_backup_folder_are_kept_and_the_log_says_so(repo):
    asked = _ask_with_files(repo, "plan_message", "f7", {"text": "Look.", "comments": {}})
    assert _apply(repo) == [
        "F7's files: no backup folder is set, so their copy there was skipped",
        "plan_message f7: queued for the lead",
    ]
    assert (repo / f".softfield/var/files/f7/{asked}-1-shot.png").read_bytes() == PNG


def test_an_empty_file_is_taken_as_any_other(repo):
    empty = (("empty.txt", b""),)
    asked = _ask_with_files(repo, "plan_message", "f7", {"text": "Look."}, empty)
    _apply(repo)
    path = f".softfield/var/files/f7/{asked}-1-empty.txt"
    assert _owner_files(repo, asked) == [(path, None)]
    assert (repo / path).read_bytes() == b""


def test_a_first_message_of_files_alone_asks_to_plan_the_card_and_keeps_them(repo):
    asked = _ask_with_files(repo, "plan_message", "f7", {"text": "", "comments": {}})
    _apply(repo)
    conn = metrics.open_db(_db(repo))
    try:
        row = metrics.find_request(conn, asked)
        ids = [r["id"] for r in conn.execute("SELECT id FROM owner_files ORDER BY id")]
    finally:
        conn.close()
    assert row is not None
    assert json.loads(row["value"]) == {"text": "Plan this card.", "comments": {}, "files": ids}


def test_a_message_on_a_merged_away_card_puts_its_files_with_the_kept_one(repo):
    _merged_away(repo)
    asked = _ask_with_files(repo, "plan_message", "f12", {"text": "Look.", "comments": {}})
    _apply(repo)
    assert [path for path, _ in _owner_files(repo, asked)] == [
        f".softfield/var/files/f10/{asked}-1-shot.png",
        f".softfield/var/files/f10/{asked}-2-run.log",
    ]


def _proposed(repo: Path) -> None:
    """The lead's reply on F7, with its ADR proposal."""
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        thread = metrics.planner_thread(conn, project, "f7", NOW.isoformat())
        proposal = {
            "id": "adr-23",
            "kind": "adr",
            "title": "Parallel planners",
            "path": ".softfield/adr/23-parallel-planners.md",
            "key_points": [
                {"n": 1, "title": "Two at once", "text": "Beside developers.", "flag": False},
                {"n": 2, "title": "One branch", "text": "Each card's own.", "flag": False},
            ],
        }
        metrics.add_planner_message(
            conn, thread["id"], "lead", NOW.isoformat(), "My plan.", proposals=[proposal]
        )
    finally:
        conn.close()


def test_sending_a_proposal_back_becomes_a_message_to_the_lead(repo):
    _proposed(repo)
    asked = _ask(repo, "send_back", "f7/adr-23", _message("Nearly.", p2="Why not one?"))
    assert _apply(repo) == ["send_back f7/adr-23: queued for the lead"]
    assert _request(repo, asked) == (NOW.isoformat(), "queued for the lead")
    [(kind, subject, reason, done)] = _queued(repo)
    assert (kind, reason, done) == ("planner", "your message on F7", None)
    thread, request_id = planner.request_of(str(subject))
    assert thread == "f7"
    conn = metrics.open_db(_db(repo))
    try:
        message = metrics.find_request(conn, request_id)
    finally:
        conn.close()
    assert message is not None and message["kind"] == "plan_message"
    text, comments = planner.message(message["value"])
    assert comments == {}  # on the proposal's key points, not the reply's
    assert text == (
        "I sent back your proposal “Parallel planners” (adr-23).\n"
        "- On its key point 2 (One branch): Why not one?\n\nNearly."
    )
    [(_, owners)] = [
        (m["author"], m["text"]) for m in _thread(repo, "f7") if m["author"] == "owner"
    ]
    assert owners == text


def _noted(text: str, **comments: str) -> str:
    """A send-back's value with ``approve``: "Approve with a note" (ADR 67)."""
    return json.dumps({**json.loads(_message(text, **comments)), "approve": True})


def _planner_value(repo: Path) -> dict[str, object]:
    """The value of the one message the runner queued for the lead."""
    conn = metrics.open_db(_db(repo))
    try:
        [row] = conn.execute(
            "SELECT value FROM owner_requests WHERE kind = 'plan_message'"
        ).fetchall()
        value: dict[str, object] = json.loads(row["value"])
        return value
    finally:
        conn.close()


@pytest.mark.parametrize("kind", ["plan", "mockup", "replan"])
def test_approving_with_a_note_queues_a_message_that_keeps_the_approval(repo, kind):
    """ADR 67 item 1, F450 D2."""
    points = [{"n": 2, "title": "One branch", "text": "Each card's own."}]
    _reply(repo, "f7", {"id": "p", "kind": kind, "title": "The plan", "key_points": points})
    asked = _ask(repo, "send_back", "f7/p", _noted("Nearly.", p2="Why not one?"))
    assert _apply(repo) == ["send_back f7/p: queued for the lead"]
    assert _request(repo, asked) == (NOW.isoformat(), "queued for the lead")
    text = (
        "I approve your proposal “The plan” (p) with these changes.\n"
        "- On its key point 2 (One branch): Why not one?\n\nNearly."
    )
    assert text.startswith(planner.APPROVED_WITH_WORDS)
    assert _planner_value(repo) == {"text": text, "comments": {}, "approve": True}
    assert _owner_said(repo, "f7") == [text]


@pytest.mark.parametrize("kind", ["adr", "merge", "seed"])
def test_an_adr_a_merge_or_a_seed_is_sent_back_never_approved_with_a_note(repo, kind):
    """ADR 67 item 5: whatever the request says."""
    _reply(repo, "f7", {"id": "p", "kind": kind, "title": "It", "key_points": []})
    _ask(repo, "send_back", "f7/p", _noted("Nearly."))
    _apply(repo)
    said = "I sent back your proposal “It” (p).\n\nNearly."
    assert _planner_value(repo) == {"text": said, "comments": {}}


def test_a_plan_sent_back_without_approve_queues_the_message_as_before(repo):
    _reply(repo, "f7", {"id": "p", "kind": "plan", "title": "The plan", "key_points": []})
    _ask(repo, "send_back", "f7/p", _message("Nearly."))
    _apply(repo)
    said = "I sent back your proposal “The plan” (p).\n\nNearly."
    assert _planner_value(repo) == {"text": said, "comments": {}}


@pytest.mark.parametrize("how", ["by the owner", "on its own", "with your note"])
def test_the_settled_note_matches_each_way_a_thread_closes(how):
    assert threads.SETTLED_NOTE.match(f"Approved {how} on 2026-10-01: approved plan/f7")
    assert not threads.SETTLED_NOTE.match(f"Approved {how}: a reply's own words")


def test_sending_a_merge_back_works_as_for_any_proposal(repo):
    head = _duplicates(repo)
    asked = _ask(repo, "send_back", "f12/merge-f12", _message("Keep F12.", p1="Not the same."))
    assert _apply(repo) == ["send_back f12/merge-f12: queued for the lead"]
    assert _request(repo, asked)[1] == "queued for the lead"
    owners = [m["text"] for m in _thread(repo, "f12") if m["author"] == "owner"]
    assert owners == [
        "I sent back your proposal “One queue, said twice” (merge-f12).\n"
        "- On its key point 1 (Notes): Not the same.\n\nKeep F12."
    ]
    assert git(repo, "rev-parse", "HEAD") == head
    assert (repo / ".softfield" / "cards" / "f12-queue-once.md").is_file()


def _star_card(repo: Path, name: str = "f333-star-it") -> None:
    (repo / ".softfield" / "cards").mkdir(parents=True, exist_ok=True)
    (repo / ".softfield" / "cards" / f"{name}.md").write_text("# Milestone F333: Star it\n")


def test_a_star_request_stars_a_card_with_no_thread_yet_at_the_requests_time(repo):
    """D1: the thread row is made, as a plant's is; starred holds when the owner asked."""
    _star_card(repo)
    assert _starred(repo, "f333") == "no thread"
    asked = _ask(repo, "star", "f333", "on")
    assert _apply(repo, at=LATER_TIME) == ["star f333: starred F333"]
    assert _starred(repo, "f333") == NOW.isoformat()
    assert _request(repo, asked) == (LATER_TIME.isoformat(), "starred F333")
    _ask(repo, "star", "f333-star-it", "on")
    assert _apply(repo, at=LATER_TIME) == ["star f333-star-it: F333 is starred already"]
    assert _starred(repo, "f333") == NOW.isoformat()


def test_a_star_request_off_unstars_the_thread(repo):
    _star_card(repo)
    _ask(repo, "star", "f333", "on")
    _ask(repo, "star", "f333", "off")
    assert _apply(repo) == ["star f333: starred F333", "star f333: unstarred F333"]
    assert _starred(repo, "f333") is None
    _ask(repo, "star", "f333", "off")
    assert _apply(repo) == ["star f333: F333 is not starred"]


def test_a_star_request_is_refused_with_a_plain_reason(repo):
    """D3: on or off only; a card the project doesn't have, or no card, is refused and no
    thread is made."""
    _star_card(repo)
    _ask(repo, "star", "f333", "yes")
    _ask(repo, "star", "f404", "on")
    _ask(repo, "star", "general", "on")
    _ask(repo, "star", "../etc", "on")
    assert _apply(repo) == [
        "star f333: star is on or off, not 'yes'",
        "star f404: this project has no card F404",
        "star general: only a card's thread is starred, not the general one",
        "star ../etc: a thread is a card's key or general, not '../etc'",
    ]
    assert _starred(repo, "f333") == "no thread"
    assert _starred(repo, "f404") == "no thread"
    assert _starred(repo, "general") == "no thread"


def test_the_dashboard_sends_a_star():
    from factory_dashboard.requests import KINDS

    assert requests.STAR in KINDS


def test_one_proposal_approved_and_one_rejected_closes_as_approved(repo):
    """The general thread lists a merge and a seed: approving the merge leaves the seed open;
    rejecting the seed closes the thread, as approved since something was."""
    _duplicates(repo, thread="general")
    seed: dict[str, Any] = {
        "id": "seed-1",
        "kind": "seed",
        "title": "Ducks",
        "path": None,
        "key_points": [],
    }
    _reply(repo, "general", MERGE, seed)
    _ask(repo, "approve_plan", "general")
    _apply(repo)
    assert not _archived(repo, "general")
    asked = _ask(repo, "reject", "general/seed-1")
    _apply(repo)
    assert _request(repo, asked)[1] == "rejected seed-1"
    assert _archived(repo, "general") and _why(repo, "general") == "approved"
    # the closing line doesn't call the reject an approval
    assert _thread(repo, "general")[-1]["text"] == (
        "Settled by the owner on 2026-10-01: rejected seed-1"
    )


def test_planting_the_last_open_seed_of_a_card_thread_closes_it(repo):
    """f303-05: a card thread's seed settles on that thread, as approving a plan does."""
    _duplicates(repo)
    seed: dict[str, Any] = {
        "id": "seed-1",
        "kind": "seed",
        "title": "Ducks",
        "path": None,
        "key_points": [],
    }
    _reply(repo, "f12", seed, {**seed, "id": "seed-2", "title": "Geese"})
    _ask(repo, "plant", "f12/seed-1", None)
    _apply(repo)
    assert not _archived(repo, "f12")  # seed-2 is still open
    asked = _ask(repo, "plant", "f12/seed-2", None)
    _apply(repo)
    result = _request(repo, asked)[1]
    assert str(result).startswith("planted ")
    assert _archived(repo, "f12") and _why(repo, "f12") == "approved"
    assert _thread(repo, "f12")[-1]["text"] == f"Approved by the owner on 2026-10-01: {result}"


def test_a_message_on_a_merged_away_thread_goes_to_the_kept_card(repo):
    """The owner wrote "Go" on F107, whose card was merged away, and the lead could only
    answer "F107 has no card" (2026-10-13): the message is the kept thread's, and the old
    thread says where it went."""
    _merged_away(repo)
    asked = _say(repo, "f12", "Go.")
    _apply(repo)
    assert _request(repo, asked)[1] == "queued for the lead on F10, where F12 was merged"
    assert _owner_said(repo, "f10")[-1] == "Go."
    assert _owner_said(repo, "f12") == []
    pointer = _thread(repo, "f12")[-1]
    assert pointer["author"] == "lead" and "/planning/f10" in str(pointer["text"])
    assert "Your message went to F10" in str(pointer["text"])
    assert _archived(repo, "f12") and not _archived(repo, "f10")
    [subject] = [s for kind, s, _, done in _queued(repo) if kind == "planner" and done is None]
    assert str(subject).startswith("f10#")


def test_a_message_on_a_key_merged_into_two_cards_or_planted_again_stays_there(repo):
    """Before f109-02 a key was reused (F64, F73, F107): with two kept cards the runner can't
    tell which the owner means, and a key with a card again is that card's thread."""
    _merged_away(repo)
    docs = repo / ".softfield" / "cards"
    other = planner.merged_card(
        KEPT.replace("F10", "F11"), "x", "From F12: y (merged by the lead on 2026-10-02)"
    )
    (docs / "f11-other.md").write_text(other)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a second merge of F12")
    asked = _say(repo, "f12", "Which one?")
    _apply(repo)
    assert _request(repo, asked)[1] == "queued for the lead"
    assert _owner_said(repo, "f12") == ["Which one?"]
    (docs / "f11-other.md").unlink()
    (docs / "f12-again.md").write_text(DUPLICATE)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "F12 planted again")
    asked = _say(repo, "f12", "And now?")
    _apply(repo)
    assert _request(repo, asked)[1] == "queued for the lead"
    assert _owner_said(repo, "f12")[-1] == "And now?"


# --- archiving a thread (the owner, 2026-10-07) ---------------------------------------------


def test_archiving_a_thread_stamps_it_and_clears_its_needs_you_item(repo):
    _talked_about(repo, "f7")
    asked = _ask(repo, "archive", "f7", "on")
    assert _apply(repo) == ["archive f7: archived F7"]
    assert _request(repo, asked) == (NOW.isoformat(), "archived F7")
    found = _thread_row(repo, "f7")
    assert found["archived"] == NOW.isoformat() and found["items"] == []
    _ask(repo, "archive", "f7", "on")
    assert _apply(repo) == ["archive f7: F7 is archived already"]


def test_unarchive_and_a_new_message_both_open_a_thread_again(repo):
    _talked_about(repo, "f7")
    _ask(repo, "archive", "f7", "on")
    _apply(repo)
    _ask(repo, "archive", "f7", "off")
    assert _apply(repo) == ["archive f7: F7 is open again"]
    assert _thread_row(repo, "f7")["archived"] is None
    _ask(repo, "archive", "f7", "off")
    assert _apply(repo) == ["archive f7: F7 is not archived"]
    _ask(repo, "archive", "f7", "on")
    _apply(repo)
    _ask(repo, "plan_message", "f7", json.dumps({"text": "One more thing.", "comments": {}}))
    _apply(repo)
    assert _thread_row(repo, "f7")["archived"] is None  # replying opens it again


def test_the_owners_archive_says_by_you_and_opening_clears_it(repo):
    _talked_about(repo, "f7")
    _ask(repo, "archive", "f7", "on")
    _apply(repo)
    assert _thread_row(repo, "f7")["archived_why"] == "by you"
    _ask(repo, "plan_message", "f7", json.dumps({"text": "Again.", "comments": {}}))
    _apply(repo)
    assert _thread_row(repo, "f7")["archived_why"] is None


@pytest.mark.parametrize(
    ("subject", "value", "result"),
    [
        ("f8", "on", "F8 has no thread to archive"),
        ("f7", "yes", "archive is on or off, not 'yes'"),
        ("x y", "on", "a thread is a card's key or general, not 'x y'"),
    ],
)
def test_an_archive_the_runner_cant_apply_says_why(repo, subject, value, result):
    _talked_about(repo, "f7")
    asked = _ask(repo, "archive", subject, value)
    _apply(repo)
    assert _request(repo, asked)[1] == result
    assert _thread_row(repo, "f7")["archived"] is None


# --- a thread closes once every proposal is settled (F31 D1) ---------------------------------


def test_planting_every_seed_of_the_reply_closes_the_general_thread(repo):
    """F31 D1: one seed planted leaves the thread on the desk; the last one closes it with a
    lead line and resolves its item. An ADR still open keeps it open."""
    _f6(repo)
    _seeded(repo)  # seed-1 and an ADR
    _talked_about(repo, "general")
    _ask(repo, "plant", "general/seed-1", json.dumps({"area": "factory"}))
    _apply(repo)
    assert _thread_row(repo, "general")["archived"] is None  # the ADR is still open
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        thread = metrics.planner_thread(conn, project, "general", NOW.isoformat())["id"]
        seed_3 = {**SEED_2, "id": "seed-3", "title": "Three"}
        metrics.add_planner_message(
            conn, thread, "lead", NOW.isoformat(), "Two seeds.", proposals=[SEED_2, seed_3]
        )
    finally:
        conn.close()
    _ask(repo, "plant", "general/seed-2", None)
    _apply(repo)
    assert _thread_row(repo, "general")["archived"] is None  # seed-3 still open
    refused = _ask(repo, "plant", "general/seed-9", None)
    _apply(repo)
    assert "no proposal" in str(_request(repo, refused)[1])
    assert _thread_row(repo, "general")["archived"] is None  # a refusal settles nothing
    asked = _ask(repo, "plant", "general/seed-3", None)
    _apply(repo)
    found = _thread_row(repo, "general")
    assert found["archived"] == NOW.isoformat() and found["archived_why"] == "approved"
    assert found["items"] == []
    result = _request(repo, asked)[1]
    conn = metrics.open_db(_db(repo))
    try:
        said = metrics.planner_messages(conn, found["id"])
    finally:
        conn.close()
    assert said[-1]["author"] == "lead"
    assert said[-1]["text"] == f"Approved by the owner on 2026-10-01: {result}"


def test_a_thread_with_no_proposals_stays_until_the_owner_archives_it(repo):
    _talked_about(repo, "f7")
    _ask(repo, "approve_plan", "f7", None)
    _apply(repo)
    assert _thread_row(repo, "f7")["archived"] is None


# --- Sign off closes the card's conversation when nothing in it waits (F481 D1 to D3) ----------

BEFORE = NOW - timedelta(hours=1)  # a message written before the owner pressed Sign off
PICK = NOW + timedelta(minutes=2)  # when the runner applies the Sign off pressed at NOW
QUESTION = {"n": 1, "title": "Which?", "outcome": "question"}
PLAN_M1 = {"id": "plan", "kind": "plan", "title": "The plan"}


def _wrote(
    repo: Path, author: str = "lead", at: Any = BEFORE, card: str = "m1", **fields: Any
) -> None:
    """A message on the card's thread, with its planning item open."""
    conn = metrics.open_db(_db(repo))
    try:
        conn.execute("PRAGMA foreign_keys = OFF")  # no job row: only that one is named is read
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        found = metrics.planner_thread(conn, project, card, BEFORE.isoformat())
        metrics.add_planner_message(conn, found["id"], author, at.isoformat(), "Words.", **fields)
        metrics.upsert_owner_item(
            conn, project, planner.PLANNING, card, text="answers", created=BEFORE.isoformat()
        )
    finally:
        conn.close()


def _signed_off(repo: Path, key: str = "m1") -> list[str]:
    asked = _ask(repo, "signoff", key)
    lines = _apply(repo, at=PICK)
    assert _request(repo, asked) == (PICK.isoformat(), f"signed off {key}")
    return lines


def _open(repo: Path, card: str = "m1") -> bool:
    """Whether the card's thread is still on the desk, its item with it."""
    row = _thread_row(repo, card)
    assert (row["archived"] is None) == bool(row["items"])
    return row["archived"] is None


@pytest.mark.parametrize("last", ["reply", "note", "settled proposal"])
def test_a_signoff_archives_a_conversation_with_nothing_waiting(repo, last):
    _milestone(repo)
    if last == "reply":
        _wrote(repo, points=[{"n": 1, "title": "Done.", "outcome": "info"}], job_id=7)
    elif last == "note":
        _wrote(repo, points=[], job_id=7)
        _wrote(repo)
    else:
        _wrote(repo, points=[], proposals=[PLAN_M1], job_id=7, at=BEFORE)
        conn = metrics.open_db(_db(repo))
        try:
            project = metrics.upsert_project(conn, repo.name, repo=str(repo))
            done = metrics.add_request(conn, project, "reject", "m1/plan", None, NOW.isoformat())
            metrics.finish_request(conn, done, NOW.isoformat(), "rejected plan")
        finally:
            conn.close()
        _wrote(repo, points=[], job_id=8)
    said = _thread(repo, "m1")
    assert _signed_off(repo) == ["signoff m1: signed off m1"]
    assert not _open(repo)
    assert _why(repo, "m1") == "signed off"
    assert _thread(repo, "m1") == said  # no line added


@pytest.mark.parametrize(
    "waits",
    [
        "owner's message",
        "runner's message",
        "queued job",
        "question",
        "question with options",
        "open proposal",
        "sent back proposal",
        "reply after the press",
        "broken reply",
    ],
)
def test_a_signoff_leaves_a_conversation_that_waits_for_the_owner(repo, waits):
    _milestone(repo)
    if waits == "owner's message":
        _wrote(repo, "owner")
    elif waits == "runner's message":
        _wrote(repo, planner.RUNNER)
    elif waits == "queued job":
        _wrote(repo, points=[], job_id=7)
        conn = metrics.open_db(_db(repo))
        try:
            project = metrics.upsert_project(conn, repo.name, repo=str(repo))
            at = BEFORE.isoformat()
            metrics.queue_job(conn, project, planner.PLANNER, "m1#3", "your message", at)
        finally:
            conn.close()
    elif waits == "question":
        _wrote(repo, points=[QUESTION], job_id=7)
    elif waits == "question with options":
        _wrote(repo, points=[{**QUESTION, "options": ["a", "b"], "pick": "a"}], job_id=7)
    elif waits in ("open proposal", "sent back proposal"):
        _wrote(repo, points=[], proposals=[PLAN_M1], job_id=7)
        if waits == "sent back proposal":
            conn = metrics.open_db(_db(repo))
            try:
                project = metrics.upsert_project(conn, repo.name, repo=str(repo))
                sent = metrics.add_request(
                    conn, project, "send_back", "m1/plan", _message("No."), NOW.isoformat()
                )
                metrics.finish_request(conn, sent, NOW.isoformat(), "queued for the lead")
            finally:
                conn.close()
        _wrote(repo, points=[], proposals=[], job_id=8)
    elif waits == "reply after the press":
        _wrote(repo, points=[], job_id=7, at=NOW + timedelta(seconds=1))
    else:
        _wrote(repo, job_id=7)
    assert _signed_off(repo) == ["signoff m1: signed off m1"]
    assert _open(repo)


def test_a_signoff_by_a_cards_full_key_archives_its_conversation(repo):
    """As the dashboard sends it: the request has the full key, the thread the short one."""
    cards = repo / ".softfield" / "cards"
    cards.mkdir(parents=True)
    (cards / "f7-one-queue.md").write_text("# Milestone F7: one queue\n\n> **State:** ready\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "docs")
    _wrote(repo, card="f7", points=[], job_id=7)
    assert _signed_off(repo, "f7-one-queue") == [
        "signoff f7-one-queue: signed off f7-one-queue",
    ]
    assert not _open(repo, "f7")


def test_a_signoff_compares_the_press_and_the_reply_as_times(repo):
    """The same moment written in another zone sorts later as text, and isn't later."""
    _milestone(repo)
    _wrote(repo, points=[], job_id=7, at=BEFORE.astimezone(timezone(timedelta(hours=5))))
    _signed_off(repo)
    assert not _open(repo)


def test_a_signoff_with_no_conversation_makes_none(repo):
    _milestone(repo)
    assert _signed_off(repo) == ["signoff m1: signed off m1"]
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.find_project(conn, repo.name)
        assert project is not None
        assert metrics.find_thread(conn, project, "m1") is None
    finally:
        conn.close()


def test_a_signoff_leaves_an_archived_conversation_its_reason_and_time(repo):
    _milestone(repo)
    _wrote(repo, points=[], job_id=7)
    _ask(repo, "archive", "m1", "on")
    _apply(repo, at=BEFORE)
    _signed_off(repo)
    row = _thread_row(repo, "m1")
    assert (row["archived"], row["archived_why"]) == (BEFORE.isoformat(), "by you")


def test_a_refused_signoff_leaves_the_conversation_open(repo):
    _milestone(repo)
    write_task(repo / ".softfield" / "tasks" / "escalated", "m1-02-photos")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "escalated")
    _wrote(repo, points=[], job_id=7)
    asked = _ask(repo, "signoff", "m1")
    _apply(repo)
    assert str(_request(repo, asked)[1]).startswith("work is left")
    assert _open(repo)


def test_a_failure_closing_the_conversation_never_fails_the_signoff(repo, monkeypatch):
    _milestone(repo)
    _wrote(repo, points=[], job_id=7)

    def broken(*args: Any) -> None:
        raise ValueError("boom")

    monkeypatch.setattr(threads, "_latest", broken)
    assert _signed_off(repo) == [
        "signoff m1: signed off m1",
        "signoff m1: the conversation stayed open (ValueError: boom)",
    ]
    assert _open(repo)


def test_a_message_after_the_signoff_opens_the_conversation_again(repo):
    _milestone(repo)
    _wrote(repo, points=[], job_id=7)
    _signed_off(repo)
    assert not _open(repo)
    _say(repo, "m1", "One more thing.")
    _apply(repo)
    row = _thread_row(repo, "m1")
    assert (row["archived"], row["archived_why"]) == (None, None)
