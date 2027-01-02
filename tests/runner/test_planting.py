"""A card made or unmade without Claude, each through the owner's request
(``runner/planting.py``): a plant, the lane it may ask for, a seed dropped, a taken name, a
merged card split off, where an idea came from and the clean-up card's gathering."""

import json
from pathlib import Path

import pytest

from runner import card_docs, metrics, planner, planting, requests
from runner.gitops import Git, GitError
from tests.runner.conftest import git
from tests.runner.test_requests import (
    DUCKS_CARD,
    DUPLICATE,
    KEPT,
    KEPT_PLANNED,
    LATER_TIME,
    LOG,
    NOW,
    PNG,
    _apply,
    _archived,
    _ask,
    _ask_with_files,
    _card_state,
    _db,
    _ducks,
    _duplicates,
    _idea,
    _items,
    _kept_gone,
    _later,
    _main_unchanged,
    _merged_away,
    _merged_with_summary,
    _message,
    _owner_files,
    _owner_said,
    _plan,
    _queued,
    _request,
    _row,
    _say,
    _starred,
    _thread,
    _ticket,
    _with,
)


def test_a_plant_to_build_queues_its_first_message_with_build(repo):
    """F321 D1: the plant asks the lead, and its message carries build for the planner job."""
    toml = repo / ".softfield" / "project.toml"
    toml.write_text('[project]\nseries = "f"\n\n' + toml.read_text())
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a factory")
    planted = _ask(repo, "plant", None, json.dumps({"text": "Blue ducks", "build": True}))
    _apply(repo)
    assert _request(repo, planted)[1] == (
        "planted .softfield/cards/f1-blue-ducks.md, queued for the lead"
    )
    conn = metrics.open_db(_db(repo))
    try:
        [message] = conn.execute(
            "SELECT value FROM owner_requests WHERE kind = 'plan_message'"
        ).fetchall()
    finally:
        conn.close()
    assert json.loads(message["value"]) == {"text": "Blue ducks", "comments": {}, "build": True}
    assert planner.builds(message["value"])
    assert [m["text"] for m in _thread(repo, "f1")] == ["Blue ducks"]


def _factory(repo: Path) -> None:
    toml = repo / ".softfield" / "project.toml"
    toml.write_text('[project]\nseries = "f"\n\n' + toml.read_text())
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a factory")


def _plan_messages(repo: Path) -> list[dict[str, object]]:
    conn = metrics.open_db(_db(repo))
    try:
        rows = conn.execute("SELECT value FROM owner_requests WHERE kind = 'plan_message'")
        return [json.loads(row["value"]) for row in rows.fetchall()]
    finally:
        conn.close()


@pytest.mark.parametrize("way", ["build", "ask"])
def test_a_lane_plant_queues_its_message_with_the_lane_and_stars_its_thread(repo, way):
    """ADR 62 items 1, 2 and 4, F380 D2 and D3: the lane rides with ask or build, and the
    thread is starred when the owner asked, so its reply goes first among the replies."""
    _factory(repo)
    value = {"text": "Blue ducks", way: True, "lane": True}
    planted = _ask(repo, "plant", None, json.dumps(value))
    _apply(repo, at=LATER_TIME)
    assert _request(repo, planted)[1] == (
        "planted .softfield/cards/f1-blue-ducks.md, queued for the lead"
    )
    words = {"text": "Blue ducks", "comments": {}, "lane": True}
    assert _plan_messages(repo) == [{**words, "build": True} if way == "build" else words]
    assert _starred(repo, "f1") == NOW.isoformat()


def test_a_lane_plant_with_neither_ask_nor_build_plants_a_seed_and_says_the_lane_was_left_out(
    repo,
):
    """ADR 62 item 4: never refused; nothing runs, so there is no lane."""
    _factory(repo)
    planted = _ask(repo, "plant", None, json.dumps({"text": "Blue ducks", "lane": True}))
    _apply(repo)
    assert _request(repo, planted)[1] == (
        "planted .softfield/cards/f1-blue-ducks.md;"
        " the fast lane left out: it is for Ask the lead or Build"
    )
    assert _plan_messages(repo) == []
    assert _starred(repo, "f1") == "no thread"


def test_a_plain_plant_to_build_stars_nothing(repo):
    _factory(repo)
    _ask(repo, "plant", None, json.dumps({"text": "Blue ducks", "build": True}))
    _apply(repo)
    assert _starred(repo, "f1") is None


# --- `drop_seed`: the owner removes a seed they no longer want (f6-17) ------------------------

SEED_CARD = (
    "# Milestone F11: a test\n\n> **State:** idea · **Area:** factory\n\n## Notes\nA test.\n"
)


def _seeded(repo: Path, card: str = SEED_CARD) -> str:
    """F11's card on main and on the board, a thread with a pending message and a reply the
    owner hasn't answered; main's head."""
    docs = repo / ".softfield" / "cards"
    docs.mkdir(parents=True, exist_ok=True)
    (docs / "f11-test.md").write_text(card)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a seed")
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        metrics.upsert_milestone(conn, project, "f11-test", title="a test", state="idea")
        found = metrics.planner_thread(conn, project, "f11", NOW.isoformat())
        metrics.add_planner_message(conn, found["id"], "lead", NOW.isoformat(), "Noted.")
        for thread in ("f11", "f7"):
            metrics.queue_job(conn, project, "planner", f"{thread}#1", "a message", NOW.isoformat())
            metrics.upsert_owner_item(
                conn, project, planner.PLANNING, thread, text="answers", created=NOW.isoformat()
            )
    finally:
        conn.close()
    return git(repo, "rev-parse", "HEAD")


def _seeded_with_a_ticket(repo: Path) -> None:
    _seeded(repo)
    _later(repo, "f11-01-a")


def test_dropping_a_seed_removes_its_card_in_one_commit_and_closes_its_thread(repo):
    head = _seeded(repo)
    asked = _ask(repo, "drop_seed", "f11")
    assert _apply(repo) == ["drop_seed f11: removed .softfield/cards/f11-test.md"]
    assert _request(repo, asked) == (NOW.isoformat(), "removed .softfield/cards/f11-test.md")
    assert not (repo / ".softfield" / "cards" / "f11-test.md").exists()
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert git(repo, "log", "-1", "--format=%s").strip() == "F11 removed"
    changed = git(repo, "show", "--name-status", "--format=", "HEAD").split("\n")
    assert list(filter(None, changed)) == ["D\t.softfield/cards/f11-test.md"]
    assert git(repo, "status", "--porcelain") == ""
    assert [(m["author"], m["text"]) for m in _thread(repo, "f11")][-1] == (
        "lead",
        "Removed by the owner on 2026-10-01.",
    )
    # its planner row closes and its Needs-you item is answered; F7's stay open
    assert [(subject, done is None) for _, subject, _, done in _queued(repo)] == [
        ("f11#1", False),
        ("f7#1", True),
    ]
    assert [(subject, open_) for _, subject, _, open_ in _items(repo)] == [
        ("f11", False),
        ("f7", True),
    ]
    assert _card_state(repo, "f11-test") == "removed"
    assert _apply(repo) == []  # finished once


def test_dropping_a_seed_with_no_thread_makes_none(repo):
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f11-test.md").write_text(SEED_CARD)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "a seed")
    asked = _ask(repo, "drop_seed", "f11-test")
    _apply(repo)
    assert _request(repo, asked)[1] == "removed .softfield/cards/f11-test.md"
    conn = metrics.open_db(_db(repo))
    try:
        assert conn.execute("SELECT count(*) FROM planner_threads").fetchone()[0] == 0
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("before", "subject", "error"),
    [
        (
            lambda repo: _seeded(repo, SEED_CARD.replace("idea", "building")),
            "f11",
            "F11 is building, not an idea: not removed",
        ),
        (
            _seeded_with_a_ticket,
            "f11",
            "F11 has tickets (.softfield/tasks/later/f11-01-a.md): not removed",
        ),
        (_seeded, "f13", "F13 has no card in .softfield/cards/: not removed"),
        (_seeded, "general", "the general thread is not a seed: not removed"),
        (_seeded, "../x", "a thread is a card's key or general, not '../x'"),
    ],
)
def test_a_drop_the_runner_cant_apply_is_refused_and_main_is_unchanged(
    repo, before, subject, error
):
    before(repo)
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "drop_seed", subject)
    _apply(repo)
    assert _request(repo, asked) == (NOW.isoformat(), error)
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert (repo / ".softfield" / "cards" / "f11-test.md").is_file()
    assert [m["text"] for m in _thread(repo, "f11")] == ["Noted."]
    assert all(done is None for *_, done in _queued(repo))
    assert _card_state(repo, "f11-test") == "idea"


def test_a_drop_git_refuses_keeps_the_owners_edit(repo):
    """git won't remove a file with an edit not committed: the edit stays (F231's review)."""
    head = _seeded(repo)
    doc = repo / ".softfield" / "cards" / "f11-test.md"
    doc.write_text(SEED_CARD + "the owner's note\n")
    asked = _ask(repo, "drop_seed", "f11")
    _apply(repo)
    assert str(_request(repo, asked)[1]).startswith("GitError: ")
    assert doc.read_text().endswith("the owner's note\n")
    assert git(repo, "rev-parse", "HEAD") == head
    assert _card_state(repo, "f11-test") == "idea"


def test_a_drop_waits_for_main(repo):
    _seeded(repo)
    git(repo, "checkout", "-q", "-b", "elsewhere")
    asked = _ask(repo, "drop_seed", "f11")
    assert _apply(repo) == ["drop_seed f11: waits for the repo to be on main"]
    assert _request(repo, asked) == (None, None)


# --- a taken name never refuses a note (F48 D1), and `again` is the desk's alone (D2) --------

SAME_DUCKS = "Yellow  ones.\n\nFor Mum.\n> not a sign-off"  # as the owner typed them again


@pytest.mark.parametrize(
    ("project", "value", "stem"),
    [
        ("", {"text": "Blue ducks"}, "m1-blue-ducks"),
        ('[project]\nseries = "h"\n', {"text": "Blue ducks"}, "h1-blue-ducks"),
        ('[project]\nseries = "bug"\n', {"text": "Blue ducks"}, "m1-blue-ducks"),
        ('[project]\nseries = "f"\n', {"text": "Blue ducks", "area": "product"}, "f1-blue-ducks"),
        ("", {"text": "Blue ducks", "area": "factory"}, "m1-blue-ducks"),
    ],
)
def test_a_note_takes_its_projects_series_whatever_its_area(repo, project, value, stem):
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(project + "\n" + toml.read_text())
    _ask(repo, "plant", None, json.dumps(value))
    assert _apply(repo) == [f"plant: planted .softfield/cards/{stem}.md"]


def test_a_note_whose_slug_a_card_has_with_other_words_plants_a_second_card(repo):
    """Two notes that only start alike: each its own card, `-2` then `-3`, asked about too."""
    _ducks(repo)
    second = _ask(repo, "plant", None, _idea("Rubber ducks", "Blue ones this time."))
    third = _ask(repo, "plant", None, _idea("Rubber ducks", "And a red one?", ask=True))
    _apply(repo)
    assert _request(repo, second)[1] == "planted .softfield/cards/f4-rubber-ducks-2.md"
    assert _request(repo, third)[1] == (
        "planted .softfield/cards/f5-rubber-ducks-3.md, queued for the lead"
    )
    assert not requests.refused(_row(repo, second)) and not requests.refused(_row(repo, third))
    milestones = repo / ".softfield" / "cards"
    assert (milestones / "f3-rubber-ducks.md").read_text() == DUCKS_CARD  # the taken card stays
    assert (
        (milestones / "f4-rubber-ducks-2.md")
        .read_text()
        .endswith("## Notes\nBlue ones this time.\n")
    )
    assert (milestones / "f5-rubber-ducks-3.md").read_text().endswith("## Notes\nAnd a red one?\n")
    assert [m["text"] for m in _thread(repo, "f5")] == ["Rubber ducks\n\nAnd a red one?"]
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""


@pytest.mark.parametrize(
    ("value", "stem"),
    [
        (_idea("Rubber ducks", SAME_DUCKS, ask=True), "f3-rubber-ducks"),
        (_idea("Rubber ducks"), "f3-rubber-ducks"),  # a title alone, and the card holds it
        (_idea("Rubber ducks", "Blue ones this time."), "f4-rubber-ducks-2"),  # the second card's
    ],
)
def test_the_same_words_again_are_planted_already_and_write_nothing(repo, value, stem):
    """A retried note that was planted in the meantime: its card is named, nothing is written,
    no message is sent, and the result is a worked one, so it never lands on the desk."""
    _ducks(repo)
    _ask(repo, "plant", None, _idea("Rubber ducks", "Blue ones this time."))
    _apply(repo)
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, "plant", None, value)
    assert _apply(repo) == [f"plant: planted already: .softfield/cards/{stem}.md"]
    assert _request(repo, asked) == (
        NOW.isoformat(),
        f"planted already: .softfield/cards/{stem}.md",
    )
    assert not requests.refused(_row(repo, asked))
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert sorted(p.name for p in (repo / ".softfield" / "cards").glob("*.md")) == [
        "f3-rubber-ducks.md",
        "f4-rubber-ducks-2.md",
    ]
    assert _queued(repo) == []


def test_a_one_box_note_cut_for_its_heading_is_planted_already_under_another_title(repo):
    """F31 D7: the lead names the card, so the cut heading is gone from it; the note's words
    under Notes still say it is the same note."""
    note = "The didnt go through cards try again " + "and again " * 8 + "until they are dismissed."
    _ducks(repo)
    _ask(repo, "plant", None, json.dumps({"text": note}))
    [line] = _apply(repo)
    rel = line.removeprefix("plant: planted ")
    doc = (repo / rel).read_text()
    title = doc.splitlines()[0]
    assert title.endswith("…")
    (repo / rel).write_text(doc.replace(title, "# Milestone F4: Try again plants a note, once"))
    git(repo, "commit", "-q", "-am", "the lead names the card")
    asked = _ask(repo, "plant", None, json.dumps({"text": note, "again": "1"}))
    _apply(repo)
    assert _request(repo, asked)[1] == f"planted already: {rel}"


def test_the_runner_reads_nothing_from_again(repo):
    """F48 D2: the retried request's id rides in the value for the desk; a plant and a message
    carrying it are applied as any other."""
    _ducks(repo)
    planted = _ask(repo, "plant", None, _idea("Parallel planners", again="7"))
    said = _ask(repo, "plan_message", "f3", json.dumps({"text": "Go.", "again": "8"}))
    _apply(repo)
    assert _request(repo, planted)[1] == "planted .softfield/cards/f4-parallel-planners.md"
    assert _request(repo, said)[1] == "queued for the lead"
    assert [m["text"] for m in _thread(repo, "f3")] == ["Go."]


# --- `split`: a card merged away comes back as its own card (f311-02, D2) ----------------------

CARD_10 = ".softfield/cards/f10-one-queue.md"
CARD_12 = ".softfield/cards/f12-queue-once.md"
EXPORT_12 = ".softfield/planning/f12-queue-once.md"
SPLIT_12 = f"F12 is its own card again, split back out of F10: {CARD_12}"


def _unread(repo: Path, card: str) -> list[str]:
    conn = metrics.open_db(_db(repo))
    try:
        project = metrics.find_project(conn, repo.name)
        assert project is not None
        return metrics.unread_merges(
            conn, metrics.planner_thread(conn, project, card, NOW.isoformat())["id"]
        )
    finally:
        conn.close()


def _open_rows(repo: Path) -> list[object]:
    return [subject for _, subject, _, done in _queued(repo) if done is None]


@pytest.mark.parametrize("kept", [KEPT, KEPT_PLANNED, KEPT + "\n## Outcome\n- One.\n"])
def test_a_split_brings_a_merged_card_back_as_it_was_in_one_commit(repo, kept):
    _duplicates(repo, kept)
    _ask(repo, "approve_plan", "f12")
    _apply(repo)
    head = git(repo, "rev-parse", "HEAD")
    assert (repo / EXPORT_12).is_file() and _unread(repo, "f10") == ["f12"]
    rows = _queued(repo)
    asked = _ask(repo, requests.SPLIT, "f12")
    assert _apply(repo) == [f"split f12: {SPLIT_12}"]
    assert _request(repo, asked) == (NOW.isoformat(), SPLIT_12)
    assert (repo / CARD_12).read_bytes() == DUPLICATE.encode()
    assert (repo / CARD_10).read_text() == kept
    assert not (repo / EXPORT_12).exists()
    assert git(repo, "rev-parse", "HEAD~1") == head
    subject = git(repo, "log", "-1", "--format=%s").strip()
    assert subject == "F12 split back out of F10 by the owner"
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    # the board, both threads and what F10's next job reads
    assert _card_state(repo, "f12-queue-once") == "idea"
    assert not _archived(repo, "f12")
    last = [
        [m for m in _thread(repo, card) if m["author"] == "lead"][-1] for card in ("f12", "f10")
    ]
    assert [m["text"] for m in last] == [
        "Split back out of F10: this is its own card again",
        "F12 split back out: its notes are on its own card again",
    ]
    assert _unread(repo, "f10") == []
    assert _queued(repo) == rows  # no drafts on plan/f10: no job
    assert _apply(repo) == []  # finished once


def test_a_split_undoes_the_leads_own_merge_with_its_summary(repo):
    _merged_with_summary(repo)
    asked = _ask(repo, requests.SPLIT, "f12-queue-once")
    _apply(repo)
    assert _request(repo, asked)[1] == SPLIT_12
    assert (repo / CARD_10).read_text() == KEPT
    assert (repo / CARD_12).read_text() == DUPLICATE


def test_a_split_finds_a_merge_from_before_the_cards_moved_and_named_with_who_did_it(repo):
    """The older commits say "by the lead", and removed the doc from the folder of the time."""
    _with(repo, "docs/milestones/f12-queue-once.md", DUPLICATE)
    notes, source = planner.card_notes(DUPLICATE), "From F12: x (merged by the lead on 2026-09-30)"
    git(repo, "rm", "-q", "docs/milestones/f12-queue-once.md")
    (repo / CARD_10).parent.mkdir(parents=True)
    (repo / CARD_10).write_text(planner.merged_card(KEPT, notes, source))
    git(repo, "add", "-A")
    git(
        repo, "commit", "-q", "-m", "F9 plan approved by the owner; F12 merged into F10 by the lead"
    )
    asked = _ask(repo, requests.SPLIT, "f12")
    _apply(repo)
    assert _request(repo, asked)[1] == SPLIT_12
    assert (repo / CARD_12).read_text() == DUPLICATE
    assert (repo / CARD_10).read_text() == KEPT
    assert not (repo / "docs" / "milestones" / "f12-queue-once.md").exists()


@pytest.mark.parametrize(
    ("value", "there", "back"),
    [
        ("f10", "F10", "f12-first.md"),
        ("f11", "F11", "f12-second.md"),
        (None, "F11", "f12-second.md"),
        ("f9", "F11", "f12-second.md"),  # a chain: F9 holds the notes, F12 never joined it
    ],
)
def test_a_split_undoes_the_merge_into_the_card_it_names(repo, value, there, back):
    """A key planted and merged twice before f109-02, as F107 was into F73, then into F95."""
    docs = {"F10": KEPT, "F11": KEPT.replace("F10", "F11")}
    cards = repo / ".softfield" / "cards"
    for name, doc in docs.items():
        _with(repo, f".softfield/cards/{name.lower()}-kept.md", doc)
    for name, was in (("F10", "f12-first.md"), ("F11", "f12-second.md")):
        text = DUPLICATE.replace("A single line.", was)
        _with(repo, f".softfield/cards/{was}", text)
        source = "From F12: queue once (merged by the lead on 2026-10-13)"
        merged = planner.merged_card(docs[name], planner.card_notes(text), source)
        git(repo, "rm", "-q", f".softfield/cards/{was}")
        (cards / f"{name.lower()}-kept.md").write_text(merged)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "-m", f"F12 merged into {name} by the lead")
    asked = _ask(repo, requests.SPLIT, "f12", value)
    _apply(repo)
    said = f"F12 is its own card again, split back out of {there}: .softfield/cards/{back}"
    assert _request(repo, asked)[1] == said
    assert [p.name for p in cards.glob("f12-*.md")] == [back]
    assert (cards / back).read_text() == DUPLICATE.replace("A single line.", back)
    for name, doc in docs.items():
        assert ((cards / f"{name.lower()}-kept.md").read_text() == doc) == (name == there)


def test_a_message_after_a_split_stays_on_the_cards_own_thread(repo):
    _merged_away(repo)
    _ask(repo, requests.SPLIT, "f12")
    asked = _say(repo, "f12", "Explore it more.")
    _apply(repo)
    assert _request(repo, asked)[1] == "queued for the lead"
    assert _owner_said(repo, "f12") == ["Explore it more."]
    [subject] = _open_rows(repo)
    assert str(subject).startswith("f12#")


def test_a_split_asks_the_lead_to_check_the_kept_cards_drafts(repo):
    _merged_away(repo)
    _plan(repo, {".softfield/tasks/later/f10-01-a.md": _ticket("f10-01-a")}, card="f10")
    _ask(repo, requests.SPLIT, "f12")
    _apply(repo)
    [subject] = _open_rows(repo)
    assert str(subject).startswith("f10#")
    assert _owner_said(repo, "f10")[-1] == (
        "F12 was split back out of this card: check this card's drafts still fit without its notes."
    )


def test_a_split_queues_nothing_for_a_plan_branch_with_no_drafts(repo):
    _merged_away(repo)
    git(repo, "branch", "plan/f10")
    _ask(repo, requests.SPLIT, "f12")
    _apply(repo)
    assert _open_rows(repo) == []


def test_a_split_whose_section_was_edited_away_still_brings_the_card_back(repo):
    _merged_away(repo)
    _with(repo, CARD_10, KEPT + "\nThe owner's own words now.\n")
    asked = _ask(repo, requests.SPLIT, "f12")
    _apply(repo)
    said = f"{SPLIT_12}; its section wasn't found in F10's notes: nothing removed there"
    assert _request(repo, asked)[1] == said
    assert (repo / CARD_12).read_text() == DUPLICATE
    assert (repo / CARD_10).read_text() == KEPT + "\nThe owner's own words now.\n"


def test_a_split_whose_kept_card_is_gone_still_brings_the_card_back(repo):
    _merged_away(repo)
    _plan(repo, {".softfield/tasks/later/f10-01-a.md": _ticket("f10-01-a")}, card="f10")
    _kept_gone(repo)
    asked = _ask(repo, requests.SPLIT, "f12")
    _apply(repo)
    said = f"{SPLIT_12}; F10 has no card any more: nothing removed there"
    assert _request(repo, asked)[1] == said
    assert (repo / CARD_12).read_text() == DUPLICATE
    assert _open_rows(repo) == []  # no card there to check


@pytest.mark.parametrize(
    ("subject", "error"),
    [
        ("f12", f"F12 has its card already ({CARD_12}): not split"),
        ("f13", "no merge of F13 into another card was found: not split"),
        ("f1", "no merge of F1 into another card was found: not split"),
        ("general", "the general thread is not a card: not split"),
        ("../x", "a thread is a card's key or general, not '../x'"),
    ],
)
def test_a_split_the_runner_cant_apply_is_refused_and_nothing_changes(repo, subject, error):
    _duplicates(repo)
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask(repo, requests.SPLIT, subject)
    _apply(repo)
    assert _request(repo, asked) == (NOW.isoformat(), error)
    _main_unchanged(repo, head)
    assert [m["text"] for m in _thread(repo, "f12")] == ["Same idea."]
    assert _thread(repo, "f10") == [] and _queued(repo) == []


def test_a_split_whose_commit_fails_leaves_main_and_the_threads_as_they_were(repo, monkeypatch):
    _merged_away(repo)
    head = git(repo, "rev-parse", "HEAD")
    threads = [_thread(repo, card) for card in ("f10", "f12")]

    def fails(*_: object, **__: object) -> None:
        raise GitError("no commit")

    monkeypatch.setattr(Git, "commit_all", fails)
    asked = _ask(repo, requests.SPLIT, "f12")
    _apply(repo)
    assert _request(repo, asked)[1] == "GitError: no commit"
    _main_unchanged(repo, head)
    assert not (repo / CARD_12).exists() and (repo / EXPORT_12).is_file()
    assert [_thread(repo, card) for card in ("f10", "f12")] == threads
    assert _archived(repo, "f12")


def test_a_split_waits_for_a_clean_main_and_keeps_the_owners_edit(repo):
    _merged_away(repo)
    asked = _ask(repo, requests.SPLIT, "f12")
    (repo / "coucou" / "thing.py").write_text("# the owner's edit\n")
    assert _apply(repo) == ["split f12: waits for a clean main: a split commits on it"]
    assert (repo / "coucou" / "thing.py").read_text() == "# the owner's edit\n"
    git(repo, "checkout", "-q", "--", "coucou/thing.py")
    git(repo, "checkout", "-q", "-b", "elsewhere")
    assert _apply(repo) == ["split f12: waits for the repo to be on main"]
    assert _request(repo, asked) == (None, None)


def test_a_split_leaves_another_projects_card_of_the_same_key_alone(repo):
    _merged_away(repo)
    at = NOW.isoformat()
    conn = metrics.open_db(_db(repo))
    try:
        other = metrics.upsert_project(conn, "other", repo="/elsewhere")
        metrics.upsert_milestone(conn, other, "f12-queue-once", title="x", state="removed")
        ids = [metrics.planner_thread(conn, other, card, at)["id"] for card in ("f10", "f12")]
        metrics.set_unread_merges(conn, ids[0], ["f12"])
        metrics.set_thread_archived(conn, ids[1], at, planner.APPROVED)
    finally:
        conn.close()
    _ask(repo, requests.SPLIT, "f12")
    _apply(repo)
    conn = metrics.open_db(_db(repo))
    try:
        assert metrics.unread_merges(conn, ids[0]) == ["f12"]
        assert [list(metrics.planner_messages(conn, i)) for i in ids] == [[], []]
        there = metrics.find_thread(conn, other, "f12")
        assert there is not None and there["archived"] == at
        state = conn.execute("SELECT state FROM milestones WHERE project_id = ?", (other,))
        assert state.fetchone()["state"] == "removed"
    finally:
        conn.close()


def test_taking_a_merge_out_of_a_card_leaves_the_other_merges_and_sections():
    """The inverse of ``merged_card``, whatever the order, with a note whose own top heading
    ``card_notes`` moved down to the level of a merge's."""
    notes = planner.card_notes("# M\n\n## Notes\nOne.\n# A heading\nTwo.\n")
    source = "From F12: queue once (merged by the lead on 2026-10-01)"
    other = "From F64: again (merged by the owner on 2026-10-02)"
    for doc in (KEPT, KEPT_PLANNED, KEPT + "\n## Outcome\n- One.\n"):
        only = planner.merged_card(doc, "b", other)
        first = planner.merged_card(planner.merged_card(doc, notes, source), "b", other)
        last = planner.merged_card(only, notes, source, summary="Said.\n# Loud")
        assert planner.without_merged(first, "f12", notes) == only
        assert planner.without_merged(last, "f12", notes) == only
        assert planner.without_merged(only, "f64", "b") == doc
    assert planner.without_merged(KEPT, "f12", notes) is None
    assert planner.without_merged(planner.merged_card(KEPT, "b", source), "f1", "b") is None


# --- a planted card says where its idea came from (F299 D2) -----------------------------------


@pytest.mark.parametrize(
    ("more", "fields"),
    [
        ({}, "owner"),
        ({"from": "f286/3"}, "review · **From:** F286 · **Edited:** no"),
        ({"from": "f286/3", "edited": True}, "review · **From:** F286 · **Edited:** yes"),
        ({"from": "projects", "ask": True}, "projects · **Edited:** no"),
        ({"from": "somewhere"}, "owner"),
    ],
)
def test_a_planted_cards_header_says_where_its_idea_came_from(repo, more, fields):
    _factory(repo)
    asked = _ask(repo, "plant", None, json.dumps({"text": "Count the ducks", **more}))
    _apply(repo)
    rel = ".softfield/cards/f1-count-the-ducks.md"
    assert str(_request(repo, asked)[1]).startswith(f"planted {rel}")
    doc = (repo / rel).read_text()
    assert f"\n> **State:** idea · **Origin:** {fields}\n> Planted by the owner on " in doc
    assert doc.endswith("## Notes\nCount the ducks\n")


def test_a_clean_up_card_says_the_review_its_first_line_came_from(repo):
    _factory(repo)
    _simpler(repo, "Simpler: drop one helper.", **{"from": "f50/1"})
    doc = (repo / CLEAN_UPS).read_text()
    assert "**Origin:** review · **From:** F50 · **Edited:** no\n" in doc


# --- Simpler: lines gather on one clean-up card (F398 D1 to D4) --------------------------------

ONE = "Simpler: in `a.py`, drop one helper. From M50's review."
TWO = "Simpler: in `b.py`, merge two loops. From M50's review."
FIFTH = "Simpler: in `c.py`, share one fixture. From M51's review."
SIXTH = "Simpler: in `d.py`, drop a branch. From M52's review."
CLEAN_UPS = ".softfield/cards/f1-clean-ups-from-reviews.md"
CLEAN_UPS_2 = ".softfield/cards/f2-clean-ups-from-reviews-2.md"


def _simpler(repo: Path, text: str, **more: object) -> object:
    """The text planted as the dashboard sends it, applied; its result."""
    asked = _ask(repo, "plant", None, json.dumps({"text": text, "area": "factory", **more}))
    _apply(repo)
    return _request(repo, asked)[1]


def _fill(repo: Path, **more: object) -> list[object]:
    """Lines one to four, which leave the clean-up card one short of full; their results."""
    others = [f"Simpler: in `{n}.py`, drop one. From M50's review." for n in (3, 4)]
    return [_simpler(repo, line, **more) for line in (ONE, TWO, *others)]


@pytest.mark.parametrize("more", [{}, {"ask": True}, {"build": True}])
def test_a_first_simpler_line_starts_the_clean_up_card_and_queues_nothing(repo, more):
    _factory(repo)
    assert _simpler(repo, ONE, **more) == f"planted {CLEAN_UPS}"
    doc = (repo / CLEAN_UPS).read_text()
    assert doc.startswith("# Milestone F1: Clean-ups from reviews\n")
    assert doc.endswith(f"## Notes\n- {ONE}\n")
    assert _card_state(repo, "f1-clean-ups-from-reviews") == "idea"
    assert git(repo, "log", "-1", "--format=%s") == "F1 planted\n"
    assert _queued(repo) == [] and _plan_messages(repo) == []


def test_a_second_simpler_line_joins_the_card_in_a_commit_of_its_own(repo):
    _factory(repo)
    _simpler(repo, ONE)
    head = git(repo, "rev-parse", "HEAD")
    assert _simpler(repo, TWO, build=True) == f"planted {CLEAN_UPS}"
    assert (repo / CLEAN_UPS).read_text().endswith(f"## Notes\n- {ONE}\n- {TWO}\n")
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert git(repo, "log", "-1", "--format=%s") == "F1 gathers a clean-up\n"
    assert git(repo, "show", "--name-only", "--format=", "HEAD") == f"{CLEAN_UPS}\n"
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert _queued(repo) == [] and _plan_messages(repo) == []


def test_the_fifth_line_sends_the_card_to_be_planned_and_built_and_the_sixth_starts_anew(repo):
    _factory(repo)
    assert _fill(repo, build=True) == [f"planted {CLEAN_UPS}"] * 4
    assert _queued(repo) == [] and _plan_messages(repo) == []
    assert _simpler(repo, FIFTH) == f"planted {CLEAN_UPS}, queued for the lead"
    [message] = _plan_messages(repo)
    assert message == {"text": planner.GATHERED_WORDS, "comments": {}, "build": True}
    assert f"holds {planner.GATHER} clean-ups" in planner.GATHERED_WORDS
    assert planner.gathered((repo / CLEAN_UPS).read_text()) == planner.GATHER == 5
    [(kind, subject, _, done)] = _queued(repo)
    assert (kind, done) == ("planner", None) and str(subject).startswith("f1#")
    assert _simpler(repo, SIXTH) == f"planted {CLEAN_UPS_2}"
    assert (repo / CLEAN_UPS_2).read_text().endswith(f"## Notes\n- {SIXTH}\n")
    assert len(_plan_messages(repo)) == 1


def test_a_lane_line_says_the_lane_was_left_out_until_the_card_is_sent(repo):
    _factory(repo)
    left = f"; {planting.LANE_LEFT_OUT}"
    assert _fill(repo, build=True, lane=True) == [f"planted {CLEAN_UPS}{left}"] * 4
    _simpler(repo, FIFTH, lane=True)
    [message] = _plan_messages(repo)
    assert message["lane"] is True and message["build"] is True
    assert _starred(repo, "f1") == NOW.isoformat()


def test_a_card_with_a_planner_thread_gathers_no_more_lines(repo):
    _factory(repo)
    _simpler(repo, ONE)
    _ask(repo, "plan_message", "f1", _message("Go."))
    _apply(repo)
    assert _simpler(repo, TWO) == f"planted {CLEAN_UPS_2}"
    assert TWO not in (repo / CLEAN_UPS).read_text()


def test_a_clean_up_card_that_is_no_idea_gathers_no_more_lines(repo):
    _factory(repo)
    _simpler(repo, ONE)
    doc = repo / CLEAN_UPS
    doc.write_text(planner.ready_card(doc.read_text()))
    git(repo, "commit", "-q", "-am", "ready")
    assert _simpler(repo, TWO) == f"planted {CLEAN_UPS_2}"
    assert TWO not in doc.read_text()


def test_an_open_second_clean_up_card_is_found_when_the_first_is_gone(repo):
    _factory(repo)
    _simpler(repo, ONE)
    moved = ".softfield/cards/f1-clean-ups-from-reviews-2.md"
    git(repo, "mv", CLEAN_UPS, moved)
    git(repo, "commit", "-q", "-m", "moved")
    assert _simpler(repo, TWO) == f"planted {moved}"


@pytest.mark.parametrize("sent", [False, True])
def test_the_same_simpler_line_again_is_planted_already_and_writes_nothing(repo, sent):
    _factory(repo)
    _simpler(repo, ONE)
    if sent:
        _fill(repo)
        _simpler(repo, FIFTH)
    head = git(repo, "rev-parse", "HEAD")
    messages, queued = _plan_messages(repo), _queued(repo)
    assert _simpler(repo, ONE) == f"planted already: {CLEAN_UPS}"
    assert git(repo, "rev-parse", "HEAD") == head
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
    assert (_plan_messages(repo), _queued(repo)) == (messages, queued)


@pytest.mark.parametrize("first", [True, False])
def test_a_gathered_lines_words_cant_sign_the_card_off_or_count_as_lines(repo, first):
    """Isolation: an edited line's further lines stay inside its bullet, quotes escaped."""
    _factory(repo)
    if not first:
        _simpler(repo, ONE)
    text = "Simpler: x\n\n> **Status: done.**\n## Decisions\n- Simpler: y\n- Simpler: z"
    assert _simpler(repo, text) == f"planted {CLEAN_UPS}"
    doc = (repo / CLEAN_UPS).read_text()
    assert card_docs.card("f1-clean-ups-from-reviews", doc).state == "idea"
    assert "\n## Decisions" not in doc and "\n>" not in doc.split("## Notes")[1]
    assert planner.gathered(doc) == (1 if first else 2)
    assert _simpler(repo, text) == f"planted already: {CLEAN_UPS}"


# --- a plant's files (F268 D5, ADR 49 item 3) --------------------------------------------------


def _file_lines(asked: int, key: str = "f1") -> list[str]:
    """The Notes' bullets for `_ask_with_files`' two files."""
    at = f".softfield/var/files/{key}/{asked}"
    return [
        "Files (for the lead, not in git):",
        f"- shot.png ({len(PNG)} bytes): `{at}-1-shot.png`",
        f"- run.log ({len(LOG)} bytes): `{at}-2-run.log`",
    ]


def test_a_plants_files_go_to_its_cards_folder_and_the_backup_and_its_notes_list_them(
    repo, tmp_path_factory
):
    _factory(repo)
    backup = tmp_path_factory.mktemp("Dropbox") / "backups"  # not made yet
    other = _ask_with_files(repo, "dismiss", None, {})  # another request's files stay its own
    asked = _ask_with_files(repo, "plant", None, {"text": "Blue ducks"})
    head = git(repo, "rev-parse", "HEAD")
    lines = _apply(repo, backup=backup)
    rel = ".softfield/cards/f1-blue-ducks.md"
    assert f"plant: planted {rel}" in lines
    assert not any("backup" in line for line in lines)
    names = [f"{asked}-1-shot.png", f"{asked}-2-run.log"]
    for folder in (repo / ".softfield/var/files/f1", backup / "files" / repo.name):
        assert sorted(p.name for p in folder.iterdir()) == names  # no half-written one either
        assert [(folder / name).read_bytes() for name in names] == [PNG, LOG]
    assert _owner_files(repo, asked) == [
        (f".softfield/var/files/f1/{name}", None) for name in names
    ]
    assert _owner_files(repo, other) == [(None, PNG), (None, LOG)]
    doc = git(repo, "show", f"HEAD:{rel}")
    assert doc.endswith("## Notes\nBlue ducks\n\n" + "\n".join(_file_lines(asked)) + "\n")
    assert git(repo, "rev-parse", "HEAD~1") == head
    assert git(repo, "show", "--name-only", "--format=", "HEAD") == f"{rel}\n"
    assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""


def test_a_plant_sent_to_the_lead_hands_its_files_on_with_its_first_message(repo):
    _factory(repo)
    asked = _ask_with_files(repo, "plant", None, {"text": "Blue ducks", "ask": True})
    _apply(repo)
    conn = metrics.open_db(_db(repo))
    try:
        ids = [r["id"] for r in conn.execute("SELECT id FROM owner_files ORDER BY id")]
    finally:
        conn.close()
    assert _plan_messages(repo) == [{"text": "Blue ducks", "comments": {}, "files": ids}]
    assert len(_owner_files(repo, asked)) == 2


def test_without_a_backup_folder_a_plants_files_are_kept_and_the_log_says_so(repo):
    _factory(repo)
    asked = _ask_with_files(repo, "plant", None, {"text": "Blue ducks"})
    assert _apply(repo) == [
        "F1's files: no backup folder is set, so their copy there was skipped",
        "plant: planted .softfield/cards/f1-blue-ducks.md",
    ]
    assert (repo / f".softfield/var/files/f1/{asked}-1-shot.png").read_bytes() == PNG
    assert [kept for _, kept in _owner_files(repo, asked)] == [None, None]


def test_a_backup_folder_that_cant_be_written_never_fails_the_plant(repo, tmp_path_factory):
    _factory(repo)
    backup = tmp_path_factory.mktemp("Dropbox") / "a-file"
    backup.write_text("not a folder")
    asked = _ask_with_files(repo, "plant", None, {"text": "Blue ducks"})
    failed, planted = _apply(repo, backup=backup)
    assert failed.startswith("F1's files: their backup copy failed (")
    assert planted == "plant: planted .softfield/cards/f1-blue-ducks.md"
    assert (repo / f".softfield/var/files/f1/{asked}-2-run.log").read_bytes() == LOG


def test_a_plant_git_refuses_leaves_its_files_in_the_database_alone(repo, monkeypatch):
    _factory(repo)
    asked = _ask_with_files(repo, "plant", None, {"text": "Blue ducks"})
    run = Git.run

    def refuses(self: Git, *args: str, **more: bool) -> str:
        if "commit" in args:
            raise GitError("no commit")
        return run(self, *args, **more)

    monkeypatch.setattr(Git, "run", refuses)
    _apply(repo)
    assert _request(repo, asked)[1] == "GitError: no commit"
    assert _owner_files(repo, asked) == [(None, PNG), (None, LOG)]
    assert [p for p in (repo / ".softfield/var/files").rglob("*") if p.is_file()] == []


def test_the_same_words_again_with_files_keep_them_in_the_cards_folder(repo):
    _factory(repo)
    _ask(repo, "plant", None, json.dumps({"text": "Blue ducks"}))
    _apply(repo)
    head = git(repo, "rev-parse", "HEAD")
    asked = _ask_with_files(repo, "plant", None, {"text": "Blue ducks"})
    _apply(repo)
    assert _request(repo, asked)[1] == (
        "planted already: .softfield/cards/f1-blue-ducks.md;"
        " its files are in .softfield/var/files/f1/"
    )
    assert (repo / f".softfield/var/files/f1/{asked}-1-shot.png").read_bytes() == PNG
    assert git(repo, "rev-parse", "HEAD") == head


def test_a_clean_up_lines_files_are_listed_inside_its_bullet(repo):
    _factory(repo)
    first = _ask_with_files(repo, "plant", None, {"text": ONE})
    _apply(repo)
    second = _ask_with_files(repo, "plant", None, {"text": TWO})
    _apply(repo)
    doc = (repo / CLEAN_UPS).read_text()
    listed = [
        f"- {line}\n\n" + "\n".join(f"  {said}" for said in _file_lines(asked))
        for line, asked in ((ONE, first), (TWO, second))
    ]
    assert doc.endswith("## Notes\n" + "\n".join(listed) + "\n")
    assert planner.gathered(doc) == 2


@pytest.mark.parametrize(
    "value",
    [{"text": "A simpler: way to plant."}, {"title": "Simpler: a title", "thoughts": ""}],
)
def test_a_plant_that_is_no_simpler_line_gets_a_card_of_its_own(repo, value):
    _factory(repo)
    _ask(repo, "plant", None, json.dumps(value))
    _apply(repo)
    [path] = (repo / ".softfield" / "cards").glob("*.md")
    assert "clean-ups" not in path.name
