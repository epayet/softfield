---
id: f466-02-one-search-for-merges
milestone: f466-clean-ups-from-reviews-15
agent: lead
difficulty: 2
refactor: true
depends_on: []
files:
  - runner/gitops.py
  - runner/milestone.py
  - runner/review_job.py
  - tests/runner/test_gitops.py
tests:
  - tests/runner/test_gitops.py
  - tests/runner/test_milestone.py
  - tests/runner/test_review_job.py
---

### Goal
One function finds the merges of a list of tickets by their `Task:` line.

### Context
D2 in `.softfield/cards/f466-clean-ups-from-reviews-15.md`.
- New on `class Git` in `runner/gitops.py`: `merges_of(tickets, show="%H")`, a list with what `show` (a `git log` format with no space in what it prints) gives for each commit whose `Task:` line names one of `tickets`, newest first; an empty list for no tickets, without running git.
- It replaces the search built by hand in `def _plan_commit` in `runner/milestone.py`, and in `def _ticket_files` and `def _merged_since` in `runner/review_job.py`, which asks for `%cI`. The two in the review job no longer need their own check for no tickets. `_plan_commit` keeps its `if tickets:`, which also guards the search by subject.
- Leave the searches in `runner/bench.py` and `runner/due_reviews.py`: they look for something else.
- Remove the imports nothing uses any more.

### Done when
- the pattern `^Task: (…)$` for a list of tickets is built in `merges_of` only
- a new test in `tests/runner/test_gitops.py`: the merges of two tickets come newest first, a ticket whose id only starts the same (`m1-01-thing-more` beside `m1-01-thing`) is left out, and no tickets give an empty list
- existing tests keep their assertions
- the listed `tests:` pass, the existing ones before and after the change
- all gates pass (see `docs/workflow.md`)
