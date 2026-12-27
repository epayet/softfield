"""Which ticket goes next, and what holds the others (`runner.pick`)."""

import pytest

from runner import loop, pick, runs, session
from runner.tasks import load_dir
from tests.runner.conftest import git
from tests.runner.test_loop import (
    _config,
    _f9_review_due,
    _milestone_doc,
)
from tests.runner.test_waits import _card_ticket, _marked


def test_reserve_cards_follows_the_ready_tickets_only(repo):
    """F172 D3: a marked card's tickets and what they wait for, through the ready tickets; a
    dependency already done adds nothing."""
    _marked(repo, "m3")
    _card_ticket(repo, "m1-01-lead")
    _card_ticket(repo, "m1-02-lead", deps="[m1-01-lead, m1-00-done]")
    _card_ticket(repo, "m2-01-lead", deps="[m1-02-lead]")
    _card_ticket(repo, "m3-01-lead", deps="[m2-01-lead]")
    _card_ticket(repo, "m3-02-thing", agent="developer")
    _card_ticket(repo, "m4-01-lead", deps="[m1-01-lead]")
    ready = load_dir(repo / ".softfield" / "tasks" / "ready", 400)
    assert pick.reserve_cards(repo, ready) == {
        "m1-01-lead",
        "m1-02-lead",
        "m2-01-lead",
        "m3-01-lead",
        "m3-02-thing",
    }
    _milestone_doc(repo, "m3", "> **State:** building · **Reserve:** no")
    assert pick.reserve_cards(repo, ready) == set()


def test_an_escalated_ticket_of_a_marked_card_keeps_the_lane(repo):
    """F191 D2: the escalation moved the ticket out of ready/; its card's lane place stays, and
    an unmarked card's escalated ticket is not in the lane."""
    _marked(repo, "m3")
    _card_ticket(repo, "m3-01-lead")
    _card_ticket(repo, "m3-02-lead")
    _card_ticket(repo, "m4-01-lead")
    tasks = repo / ".softfield" / "tasks"
    (tasks / "escalated").mkdir(parents=True, exist_ok=True)
    for name in ("m3-02-lead", "m4-01-lead"):
        (tasks / "ready" / f"{name}.md").rename(tasks / "escalated" / f"{name}.md")
    ready = load_dir(tasks / "ready", 400)
    escalated = load_dir(tasks / "escalated", 400)
    assert pick.reserve_cards(repo, ready) == {"m3-01-lead"}
    assert pick.lane_with_escalated(repo, ready, escalated) == {"m3-01-lead", "m3-02-lead"}


def test_a_lane_cards_due_review_is_in_the_lane_only_while_it_is_on_the_way_in(repo):
    """F242 D1: marked fast lane and still ready or building."""
    _f9_review_due(repo, fast_lane=True)
    s = runs.open_session(_config(repo), None)
    assert pick.lane_reviews(repo, s.state) == ["f9"]
    runs.close_session(s)
    (repo / ".softfield" / "cards" / "f9.md").write_text(
        "# Milestone F9: a card\n\n> **State:** needs sign-off · **Fast lane:** yes\n"
    )
    git(repo, "commit", "-q", "-am", "f9 on its way out")
    s = runs.open_session(_config(repo), None)
    assert pick.lane_reviews(repo, s.state) == []
    runs.close_session(s)


def test_a_lane_cards_review_waits_for_a_checkpoint_or_escalation_of_its_own_card(repo):
    _f9_review_due(repo, fast_lane=True)
    s = runs.open_session(_config(repo), None)
    session.enqueue(s, "escalation", "f9-02-last", "failed")
    loop._queue_due_review(s)
    assert [r.kind for r in session.open_rows(s)] == ["escalation"]
    assert pick._holds_review(session.open_rows(s), "f9")
    assert not pick._holds_review(session.open_rows(s), "f90")
    runs.close_session(s)


@pytest.mark.parametrize("fast_lane", [False, True])
def test_a_queued_review_waits_for_a_checkpoint_holding_one_of_its_cards_merges(repo, fast_lane):
    """Until D1 drops the merge (the next `_queue_due_review`), the checkpoint still holds it."""
    _f9_review_due(repo, fast_lane=fast_lane)
    s = runs.open_session(_config(repo), None)
    session.enqueue(s, "review", "f9", "F9's tickets are all done")
    session.enqueue(s, "checkpoint", "f9", "after f9-01-first")
    s.state.unchecked = ["f9-01-first abc123 local-m"]
    rows = loop._runnable_rows(s, [], escalate=True, reviews=True)
    assert [(r.kind, r.subject) for r in rows] == [("checkpoint", "f9")]
    assert pick._holds_review(session.open_rows(s), "f9", {"f9"})
    assert not pick._holds_review(session.open_rows(s), "f9", {"f10"})
    runs.close_session(s)
