---
id: f343-03-one-lit-plan-helper
milestone: f343-the-queue-could-show-what-s
difficulty: 2
depends_on: []
files:
  - factory_dashboard/queue.py
  - factory_dashboard/overview.py
tests:
  - tests/factory_dashboard/test_queue.py
  - tests/factory_dashboard/test_overview.py
finding: f343-the-queue-could-show-what-s-F1
area: factory
---

## Goal
One function in `factory_dashboard/queue.py` reads the stored plan with the rows at work lit, and both the queue page and the Overview's Queue panel call it, instead of each repeating the same eleven lines.

## Context
- Today the `queue` route in `factory_dashboard/queue.py` reads `metrics.latest_queue_plan`, calls `live_jobs`, reads each project's `max_attempts` through `_config` and calls `build`. The end of `_live_context` in `factory_dashboard/overview.py` repeats those lines word for word, then `_queue_plan` in the same file reads the plan a second time and calls `build`.
- Add `lit_plan(conn, now) -> Queue | None` to `factory_dashboard/queue.py` holding those lines once (None when no plan is stored).
- The `queue` route passes `lit_plan(conn, now)` as `plan`. In `factory_dashboard/overview.py`, `_live_context`'s `"plan"` is `lit_plan(conn, now)` (imported inside the function, as `_live_jobs` is today, since `queue.py` imports from `overview.py`); delete `_queue_plan` and the block under the comment "Live jobs and max_attempts for the queue plan (F343)".
- Nothing on either page changes.

## Done when
- `lit_plan` returns None with no stored plan, and the plan's rows with the live job's row marked (its `at_work` and `attempt` filled) when one runs.
- The queue page and the Overview's Next in line draw exactly as before; their F343 tests pass unchanged.
- `factory_dashboard/overview.py` no longer reads `latest_queue_plan` itself.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 801
gate_failures: []
tokens: 1144324
```
