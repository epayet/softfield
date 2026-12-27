import pytest

from runner import claude, due_reviews, milestone, review_job, runs, session
from runner.agents import JobResult
from runner.gates import GateResult
from runner.review import RECURRED
from runner.state import State, load_state, save_state
from tests.runner.conftest import git
from tests.runner.test_loop import _config, _merged, _ticket_in
from tests.runner.test_milestone import (
    MILESTONE_DOC,
    REVIEW_DOC,
    _commit,
    _due,
    _merge,
    _review_writes,
    _reviewed_f9,
    _save,
    _tagged,
    milestone_ticket,
)
from tests.runner.test_review_job import _finish


def test_a_milestone_whose_tickets_are_all_done_is_due_for_review(repo):
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    milestone_ticket(repo, "done", "f9-02-b", "f9")
    milestone_ticket(repo, "later", "f9-03-aside", "f9")  # set aside: not part of the build
    milestone_ticket(repo, "done", "f10-01-c", "f10")
    milestone_ticket(repo, "ready", "f10-02-d", "f10")
    milestone_ticket(repo, "done", "f11-01-e", "f11")
    milestone_ticket(repo, "escalated", "f11-02-f", "f11")
    milestone_ticket(repo, "done", "bug-01-g", "bugs")  # ADR 19: no review, no sign-off
    assert due_reviews.due_reviews(repo, State()) == ["f9"]


def test_a_due_review_goes_by_the_milestones_full_key(repo):
    (repo / ".softfield" / "cards").mkdir(parents=True)
    (repo / ".softfield" / "cards" / "f9-always-on.md").write_text(MILESTONE_DOC)
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    assert due_reviews.due_reviews(repo, State()) == ["f9-always-on"]


def test_a_reviewed_or_signed_off_milestone_isnt_due_again(repo):
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    assert due_reviews.due_reviews(repo, State(review_stop={"f9": "clean"})) == []
    # A review a restart cut short carries on, from the rounds in state.json.
    restarted = State(review_counts={"f9": [2]}, review_stop={"f9": due_reviews.RESTART})
    assert due_reviews.due_reviews(repo, restarted) == ["f9"]
    reviews = repo / ".softfield" / "reviews"
    reviews.mkdir(parents=True)
    (reviews / "f9.md").write_text(REVIEW_DOC)  # reviewed interactively
    assert due_reviews.due_reviews(repo, State()) == []
    assert due_reviews.due_reviews(repo, State(review_counts={"f9": [3]})) == ["f9"]  # a Ctrl-C
    (reviews / "f9.md").unlink()
    git(repo, "tag", "f9-done")
    assert due_reviews.due_reviews(repo, State()) == []


def test_a_review_stopped_for_end_to_end_tests_the_project_doesnt_name_is_due_again(repo):
    """F135 D2: F28's and F19's reviews stopped on a `tests/e2e` the split removed. With no
    end-to-end tests in `[checks]`, that stop can only be stale: the review runs again."""
    milestone_ticket(repo, "done", "f9-01-a", "f9")
    stopped = State(review_stop={"f9": due_reviews.E2E_STOP})
    assert due_reviews.due_reviews(repo, stopped) == ["f9"]
    assert due_reviews.due_reviews(repo, State(review_stop={"f9": "clean"})) == []
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(toml.read_text().replace("[checks]\n", '[checks]\ne2e = ["tests/e2e"]\n'))
    assert due_reviews.due_reviews(repo, stopped) == []  # a real failure waits for the owner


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
    monkeypatch.setattr(due_reviews, "_commits", lambda *a: pytest.fail("read the log"))
    assert _due(repo) == []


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


def test_a_review_stopped_by_another_milestones_finding_goes_on(repo):
    """bug-65: the stops the bug recorded go when the runner starts. F290's review is under way
    again (its fix runs with no checkpoint) and due once the fix is done; a real one stays, and
    so does a signed-off card's."""
    _ticket_in(repo, "done", "f9-01-first")
    _ticket_in(repo, "ready", "f9-09-fix")
    _ticket_in(repo, "done", "f10-01-first")
    _ticket_in(repo, "done", "f11-01-first")
    git(repo, "tag", "f11-done")
    state = State(
        finding_seen={"m3-F7": 3, "f9-F1": 1, "f10-F2": 3, "f11-F1": 1},
        review_counts={"f9": [1], "f10": [1, 1, 1], "f11": [1]},
        review_stop={"f9": RECURRED, "f10": RECURRED, "f11": RECURRED},
    )
    save_state(state, _config(repo).runs_dir / "state.json")
    s = runs.open_session(_config(repo))
    assert s.state.review_stop == {"f10": RECURRED, "f11": RECURRED}
    assert review_job.under_review(s.state) == {"f9"}
    assert load_state(_config(repo).runs_dir / "state.json").review_stop == s.state.review_stop
    _finish(repo, "f9-09-fix")
    _merged(s, "f9-09-fix")
    assert session.find_row(s, session.CHECKPOINT) is None  # round 2 reads it
    assert due_reviews.due_reviews(repo, s.state) == ["f9"]
    runs.close_session(s)
