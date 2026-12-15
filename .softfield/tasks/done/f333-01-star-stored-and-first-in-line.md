---
id: f333-01-star-stored-and-first-in-line
milestone: f333-i-would-like-to-star-or
difficulty: 5
depends_on: []
files:
  - runner/metrics.py
  - runner/requests.py
  - runner/dispatch.py
  - runner/loop.py
  - factory_dashboard/coming.py
  - factory_dashboard/queue.py
tests:
  - tests/runner/test_requests.py
  - tests/runner/test_dispatch.py
  - tests/runner/test_metrics.py
  - tests/factory_dashboard/test_coming.py
agent: lead
area: factory
---

## Goal
The owner's `star` request marks a planning thread starred or not, and a starred thread's reply goes before the other planning replies in the runner's line and in the line the dashboard shows.

## Context
- Read `.softfield/cards/f333-i-would-like-to-star-or.md`, Decisions D1–D3.
- Follow the `archive` request (`ARCHIVE` in `runner/requests.py`: subject the thread, value `on` or `off`) for the new `star` kind, its refusals and its result line; the dashboard's accepted kinds come from the same list.
- The store: `planner_threads` in `runner/metrics.py` (a migration adds `starred TEXT`); a card with no thread row gets one, as a plant's does.
- The order: `dispatch.plan` and `dispatch.pick` in `runner/dispatch.py`; `work_queue` in `runner/loop.py` calls `pick`; `reply_line` in `factory_dashboard/coming.py` and the Queue page (`factory_dashboard/queue.py`) call `plan`. A planner row's subject may carry `#<message id>`.

## Done when
- A `star` request with value `on` sets `planner_threads.starred` to the request's time, creating the thread row when there is none; `off` sets it to NULL; any other value, or a card the project doesn't have, is refused with a plain reason.
- `dispatch.plan` given a `starred` set puts the planning rows (`PLANNING` kinds) of starred threads before the other planning rows, each part in today's order; every other line keeps its place, and the fast lane stays first. Without `starred` the order is today's.
- `work_queue`, `reply_line` and the Queue page pass the project's starred threads, so a starred reply is the next planner job picked and shows first in line.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
