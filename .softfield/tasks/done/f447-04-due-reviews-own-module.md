---
id: f447-04-due-reviews-own-module
agent: lead
refactor: true
milestone: f447-remove-the-imports-of-our-own
difficulty: 4
max_diff: 3000                      # a move counts its lines twice: removed and added
depends_on: [f447-03-card-docs-own-module]
commands: [cp, sed -i]
files:
  - runner/milestone.py
  - runner/due_reviews.py
  - runner/card_docs.py
  - runner/loop.py
  - runner/pick.py
  - runner/factory_plan.py
  - runner/review_job.py
  - runner/session.py
  - runner/runs.py
  - runner/requests.py
  - .softfield/project.toml
tests:
  - tests/runner/test_milestone.py
  - tests/runner/test_due_reviews.py
  - tests/runner/test_review_job.py
  - tests/runner/test_requests.py
---

### Goal
Which milestones have a review or a new round due, and which recorded stop was wrong, live in `runner/due_reviews.py`, with their tests in `tests/runner/test_due_reviews.py`; nothing the runner does changes.

### Context
Read the Decisions in `.softfield/cards/f447-remove-the-imports-of-our-own.md` (D1–D8), and follow f447-03's commit.
- To move from `runner/milestone.py`: `def _reviewed`, `def forget_wrong_stops`, `def due_reviews`, `def _new_rounds`, `def _names_card`, `def _round_tags`, `def _commits`, with `RESTART`, `E2E_STOP`, `_REVIEW_SUBJECT` and `_PLAN_APPROVED`.
- What stays: `def run_due_review`, `def _start_round`, `def _plan_commit` and `def _is_runner_commit`, which import what they need from the new module.
- The new module imports `runner/card_docs.py`, `runner/config.py`, `runner/gitops.py`, `runner/review.py`, `runner/state.py` and `runner/tasks.py`, nothing higher.
- Callers that imported these inside a function import them at the top: three in what was `runner/loop.py`, two in `runner/review_job.py`, and `forget_wrong_stops` in `def open_session`, in `runner/runs.py` since F445. Six in all. `runner/requests.py` calls `milestone.due_reviews`: from here now.
- D6: tests patch some of these on `milestone` or `loop`: patch them where the caller now reaches them.
- A test in `tests/runner/test_requests.py` calls `milestone.due_reviews` to check what a request did: it stays there and imports the new module.
- D7 for each count, then D8.

### Done when
- `runner/due_reviews.py` holds those functions and doesn't import `runner/session.py`, `runner/milestone.py` or a job module
- no module but `runner/cli.py`, or one above `runner/loop.py`, imports `runner/milestone.py`
- the table's total is 6 lower
- the tests about these functions are in `tests/runner/test_due_reviews.py` (another module's test that only calls one to check its own result stays), none renamed or edited beyond imports and patch targets
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
