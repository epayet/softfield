---
id: f416-01-skip-a-review
milestone: f416-let-me-skip-a-milestone-s
difficulty: 3
depends_on: []
files:
  - runner/milestone.py
  - runner/session.py
  - factory_dashboard/queue.py
  - docs/workflow.md
tests:
  - tests/runner/test_milestone.py
  - tests/factory_dashboard/test_queue.py
agent: lead
area: factory
---

### Goal
The owner can skip a milestone's review from the Queue page's Working now, as any other job: it stops, keeps its session, lets the next job go, and goes on from the same round.

### Context
- Read `.softfield/cards/f416-let-me-skip-a-milestone-s.md`, Decisions D1–D4.
- The skip as built by F381: `skippable` in `runner/loop.py` (runs a job, puts a skipped one away, returns None), `put_away_skipped`, `_decide_skip` and `SKIP_NOT_HERE` in `runner/session.py`.
- The review's loop: `review_milestone` in `runner/milestone.py`. Its `except Parked:` around `call_claude` is the ending to follow: the queue row stays open, the session closes, PARKED comes back.
- The button: `Row.skippable` in `factory_dashboard/queue.py` leaves reviews out; its docstring and the comment on `SKIP_NOT_HERE` say why, and both change.
- Tests to follow: `test_a_review_stopped_mid_round_parks_its_row_and_goes_on_from_that_round` in `tests/runner/test_milestone.py`, `test_in_softfield_runs_round_the_next_ticket_goes_after_a_skip` in `tests/runner/test_developer_job.py`. `test_a_job_rows_skip_names_the_job_as_its_row_does_and_a_review_has_none` in `tests/factory_dashboard/test_queue.py` pins today's rule: change it and its name.

### Done when
- with `park=True`, a skip of `review · <full key>` while the round's Claude job runs is answered as any job's, and the job stops: `review_milestone` returns PARKED, `state.review_stop` has no entry for the card, `state.review_counts` has no new round, and the review's `work_queue` row is still open with no `not_before`
- the stopped job's row is noted "skipped by you"; what the review had edited is on an `interrupted/…` branch and main is clean
- through the round `softfield run` uses (`project_round`, a new session opened after the review as `run_projects` does), another job that can go runs next, then the review runs again: same round number, the same Claude session resumed, told it was paused by the owner
- with nothing else that can go, the review goes on at once
- the job after a skipped review isn't stopped by that skip
- without `park` (`softfield milestone`, which has no queue to go back to), a review's skip is still answered `SKIP_NOT_HERE` and the review goes on
- on the Queue page, a running review's row on Working now has the Skip button and its line, and sends `skip` with the subject `review · <full key>`; one waiting for Claude has none
- `docs/workflow.md` ("The owner can skip the job in hand") no longer says a milestone's review can't be skipped; it says how one comes back
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
