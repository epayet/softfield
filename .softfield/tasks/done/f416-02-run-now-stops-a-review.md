---
id: f416-02-run-now-stops-a-review
milestone: f416-let-me-skip-a-milestone-s
difficulty: 4
depends_on: []
files:
  - runner/loop.py
  - runner/milestone.py
  - runner/cli.py
  - runner/session.py
  - factory_dashboard/queue.py
  - factory_dashboard/templates/queue.html
  - docs/workflow.md
tests:
  - tests/runner/test_milestone.py
  - tests/runner/test_session.py
  - tests/factory_dashboard/test_queue.py
finding: f416-let-me-skip-a-milestone-s-F1
agent: lead
area: factory
---

### Goal
Run this now stops a running milestone review, as it stops any other job, and the review goes on from the same round afterwards.

### Context
- `.softfield/cards/f416-let-me-skip-a-milestone-s.md` ends "with this built, it works while a review runs", and D3 of `.softfield/cards/f415-on-any-row-of-the-queue.md` says F416 would lift the wait. f416-01 made the review skippable but left `run_now_from` empty on its session, so the request still waits for the review to end.
- `take_run_now` in `runner/session.py` stops a job only for the projects in `run_now_from`. `_serve_run_now` in `runner/loop.py` sets it on each session of the round; `run_projects` then closes that session and calls `review`, and `review_milestone` in `runner/milestone.py` opens its own. The projects served have to reach it, through `_review` in `runner/cli.py` and `run_due_review`.
- Pass on what the closed session served. Don't take the projects from the stored plan: a single project's `runner run` stores none, so an old plan could name a project it doesn't serve, and the review would be stopped again and again for a row nobody starts.
- `put_away_skipped` already does the rest for a job that gave way: `state.skipped` stays unset.
- On the page, `Row.stoppable` in `factory_dashboard/queue.py` exists only to leave reviews out: with this it goes, and `_run_now` and the template use `Row.skippable` again.

### Done when
- through `run_projects` with two projects, a Run this now of a row in either one, asked while a review's Claude job runs, stops the review; that row's job is the next to start; then the review runs again with the same round number and the same Claude session
- the stopped review records no stop and no round, and isn't also passed over (`state.skipped` is None)
- under a single project's `runner run`, a request for another project's row doesn't stop the review
- without `park` (`softfield milestone`), a Run this now stops nothing, as today
- on the Queue page, with a review at work, the line beside Run this now says it stops the review and keeps its work; once asked, the review's row says "Skipping…"; a review waiting for Claude is still said to be one that can't be stopped
- `Row.stoppable` is gone, and the docstrings and `docs/workflow.md` ("The owner can run one row now") no longer say a review is waited for
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
