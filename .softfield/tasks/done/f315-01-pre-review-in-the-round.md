---
id: f315-01-pre-review-in-the-round
milestone: f315-the-copilot-pre-reviews-don-t
difficulty: 2
depends_on: []
files:
  - runner/loop.py
tests:
  - tests/runner/test_loop.py
agent: lead
area: factory
---

## Goal
`softfield run` starts Copilot's pre-review when no project has anything it can start and Claude is at its real limit, as the queue page's "Next:" already says it will.

## Context
- Read `.softfield/cards/f315-the-copilot-pre-reviews-don-t.md`, "What happened" and D1–D3.
- The pre-review step today is in `work_queue` in `runner/loop.py` (the comment "ADR 51: nothing else can start and Claude is out"), gated on `reviews and not once and take_tickets and not lane_only and not being_set_up`. `project_round` (same file) calls `work_queue` only with `lane_only=True, once=True`, `take_tickets=False` or `once=True`, so the step never runs under `softfield run`.
- The step itself, `_pre_review_turn` and `pre_review_pick`, is in `runner/review_job.py` and stays as it is; its tests are in `tests/runner/test_review_job.py` (`_pre_review_session`, `test_the_idle_turn_runs_the_pre_review_the_pick_names`).
- The queue page's side is `factory_plan` and `pre_review_next` in `runner/loop.py`: a pre-review only when no line of any project goes, skipping a project held by the owner's pause, its own pause or its archive.

## Done when
- `project_round` ends with a pass, after both ticket passes find nothing, that calls `_pre_review_round(sessions)`: for each session in order, skipping one paused by the owner, by its own pause, archived or being set up, `_pre_review_turn(s)`; the first that runs one makes the round return `(False, True)`.
- `work_queue`'s idle path calls `_pre_review_round([s])` instead of its own gated branch, only when `reviews` and `wait` and not `once` (a single project's `runner run`, as today), so the conditions live in one place.
- A test turns `project_round` over one session with nothing runnable and `review_job.pre_review_pick` stubbed to name a milestone and `review_job.pre_review` stubbed to record it: the pre-review ran once and the round returned that a job ran.
- A test with a ticket that can start in the same setup: the ticket's turn ran and no pre-review did.
- A test with the project paused by its owner: no pre-review.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
