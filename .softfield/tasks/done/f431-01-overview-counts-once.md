---
id: f431-01-overview-counts-once
milestone: f431-clean-ups-from-reviews-6
area: factory
difficulty: 3
refactor: true
depends_on: []
files:
  - factory_dashboard/overview.py
  - factory_dashboard/overview_page.py
  - factory_dashboard/meters.py
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_meters.py
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_meters.py
  - tests/factory_dashboard/test_app.py
---

### Goal
`factory_dashboard/overview.py` counts Copilot's runs with one query, and counts the ready tickets instead of building a sorted list nobody sees.

### Context
Decisions D1 and D2, and "What I found", in `.softfield/cards/f431-clean-ups-from-reviews-6.md`.

Copilot's runs, in `def _agent_allowances` of `factory_dashboard/meters.py` (its new test goes in `tests/factory_dashboard/test_meters.py`):
- One query replaces the two. **They don't count the same jobs, and both rules stay:** with a reading, the jobs `started` after it, a running one included; with no reading, only the jobs that have `ended`.
- `RAN_SINCE` is unused: delete it if it is still there. The f-string of the "Copilot ran" words stays.

The ready tickets:
- `class Queued` and `def queue` (lines 264 to 358) go. In their place, `ready_count(conn, project) -> int`: one SQL count of the project's tickets in state `ready` that have no job with outcome `running`.
- `def needs_you` takes `waiting: int`; its two callers, `def _project_live` and `def live_bar` in `factory_dashboard/overview_page.py`, pass `ready_count(conn, project)`.
- `def _drain` ignores its `key`: drop the argument at its two calls.
- Remove the imports nothing uses any more, and make the docstrings that speak of the queue's list say the count.
- Leave `factory_dashboard/queue.py` alone: its `queue` is the page's route.

In `tests/factory_dashboard/test_overview.py`, `waits`, `WAITS`, the `queue_claude_client` fixture, `write_queue`'s `waiting_claude` and the five tests from line 1899 to 1932 test only the removed list: they go. `queue_client` stays. Line 2221 calls `waits` too: it becomes `ready_count` equal to 2.

### Done when
- `Queued` and `queue` are gone from `factory_dashboard/overview.py`, and `RAN_SINCE` from `factory_dashboard/meters.py`
- with a stopped runner and two ready tickets, Now still says "2 tickets waiting and the runner is idle", and with one, "1 ticket waiting"
- a new test: a `ready` ticket with a running job isn't in `ready_count`, and another project's ready ticket isn't either
- a new test: with no reading, a Copilot job still running isn't counted; with a reading, one started after it is
- every other existing test keeps its assertions
- the listed `tests:` pass, before and after the change, except the new `ready_count` ones, which need the new function
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 2
duration_s: 5212
gate_failures: ['task-tests']
tokens: 9450154
```
