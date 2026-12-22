---
id: f355-01-waiting-jobs-wait
milestone: f355-the-queue-page-put-jobs-go
agent: lead
area: factory
difficulty: 2
depends_on: []
files:
  - runner/dispatch.py
  - tests/runner/test_dispatch.py
tests:
  - tests/runner/test_dispatch.py
---

### Goal
A queued job that can't go now is in the plan's `waits` group, whatever it waits for, so the queue's "Jobs go before any ticket" lists only jobs that can go.

### Context
- `.softfield/cards/f355-the-queue-page-put-jobs-go.md`: "Today" and Decision D1.
- `runner/dispatch.py`, `group`: today a non-ticket line is `WAITS` only when its wait starts with `RESET`. On 5 Dec every queued job had `not_before` at Claude's reset, so `_queued_line` said "waits until Mon 7 Dec 16:00" and all 15 stayed in `JOBS`.
- `runner/loop.py`, `_project_plan`: where the lines are built and `RESET` is written; leave it as it is.
- `.softfield/cards/f279-i-would-like-to-be-able.md`, D3 and D10: the groups and why a held job belongs in Waits.
- `tests/runner/test_dispatch.py`: follow `test_each_line_has_its_group_in_the_factorys_order`.

### Done when
- a queued job with `not_before` in the future, one held by `Windows(limited_until=…)`, and one held by the owner's pause (not a planner) are each in `waits`
- a queued job with no wait is in `jobs`; a lane job and every ticket keep the group they have today
- the order of `plan`'s lines is unchanged
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
