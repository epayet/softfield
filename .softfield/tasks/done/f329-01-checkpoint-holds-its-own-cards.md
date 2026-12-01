---
id: f329-01-checkpoint-holds-its-own-cards
milestone: f329-a-checkpoint-should-hold-back-only
agent: lead
difficulty: 5
depends_on: []
files:
  - runner/loop.py
  - runner/review_job.py
  - runner/dispatch.py
  - tests/runner/test_loop.py
  - tests/runner/test_review_job.py
  - tests/runner/test_dispatch.py
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_review_job.py
  - tests/runner/test_dispatch.py
---

### Goal
A card's review waits only for a checkpoint that reads that card's merges (or an escalation of its own tickets), and a checkpoint that reads a fast-lane card's merges runs in the lane.

### Context
Read "What happened" and D1–D4 in `.softfield/cards/f329-a-checkpoint-should-hold-back-only.md`, and ADR 38 in `.softfield/adr/38-no-checkpoint-the-review-will-read.md`.
In `runner/loop.py`: `_queue_due_review` and `_runnable_rows` (today they hold every review while any `SUPPORT` row is queued; F242's lane reviews use `_holds_review`, which reads the row's subject), `lane_reviews`, `work_queue` (its `lane_only` filter), `dry_run_plan`.
In `runner/review_job.py`: `_drop_covered_merges`, `_done_milestone` (a merge's short key), `note_merge` (enqueues the checkpoint with the merging ticket's card as subject), `_name_checkpoint` and `_set_reason` (keep the row's reason current; the subject joins them), `checkpoint`.
In `runner/dispatch.py`: `LANE_KINDS` and `plan`'s `lane_rows`.
`factory_dashboard/overview.py` reads `dispatch.LANE_KINDS` for the Fast lane bay; it needs no change.
`state.unchecked` entries are "ticket commit agent". A checkpoint row's subject is a card's full key.

### Done when
- With F294 (fast lane) due for review and a checkpoint queued on F314's merges, F294's review is queued and runs before it; a checkpoint holding one of F294's own merges still holds it (until D1 drops it).
- A review outside the lane is no longer held by another card's checkpoint or escalation; one of its own card's still holds it.
- When a review becomes due and its card's merges were the checkpoint's only ones, the checkpoint row is finished with no job, and the log line of ADR 38 item 4 is written.
- A checkpoint row's subject is a lane card's full key when one of its merges is that card's, else the card of its oldest merge, at enqueue and after every merge that changes its list.
- A checkpoint whose subject is a lane card's runs before planner jobs and other queued jobs, in `work_queue`, the round's lane pass and `softfield run --dry-run`; one on cards out of the lane keeps today's place.
- When Claude is held, a lane checkpoint still goes to the stand-in, as today (ADR 53).

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
