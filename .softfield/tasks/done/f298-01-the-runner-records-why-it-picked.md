---
id: f298-01-the-runner-records-why-it-picked
milestone: f298-after-the-queue-page-i-want
difficulty: 5
depends_on: []
files:
  - runner/metrics.py
  - runner/loop.py
  - runner/dispatch.py
tests:
  - tests/runner/test_metrics.py
  - tests/runner/test_loop.py
agent: lead
area: factory
---

## Goal
Every job the runner starts from a pick keeps why it was picked then: the plan's sentence, the picked line's reason, and up to three lines above it that waited, in a new `jobs.picked_why` column.

## Context
- Read `.softfield/cards/f298-after-the-queue-page-i-want.md`, D4.
- The plan the runner builds at each pick: `factory_plan` and `store_plan` in `runner/loop.py`; its lines are `PlanLine` in `runner/dispatch.py` (`reason`, `waits`, `group`), with `FactoryPlan.picked` the index of the line taken.
- Jobs are written by `start_job` in `runner/metrics.py`; add the column by a migration, as the other added columns are.
- `picked_why` is JSON: `{"sentence": …, "reason": …, "passed": [{"project": …, "kind": …, "subject": …, "waits": …}]}`; `passed` holds at most the three nearest lines above the picked one whose `waits` is set, nearest first.
- Only the first job a pick starts carries it; a later attempt, a probe, a direction or a last attempt started inside the same turn leaves it NULL.

## Done when
- After a pick starts a ticket's first attempt, that job's `picked_why` holds the plan's sentence, the picked line's reason and the waiting lines above it (none, one, three at most).
- A queued job (a review, a planner reply, a checkpoint) started from a pick carries it the same way.
- Jobs started inside the turn without a pick, and every job before the migration, have `picked_why` NULL; old databases open and migrate.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
