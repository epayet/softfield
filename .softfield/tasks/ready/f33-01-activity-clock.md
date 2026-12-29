---
id: f33-01-activity-clock
milestone: f33-overview-now-check-all-how-long
depends_on: []
agent: lead
difficulty: 4
files:
  - runner/loop.py
  - runner/session.py
  - runner/metrics.py
  - factory_dashboard/overview.py
tests:
  - tests/runner/test_metrics.py
  - tests/runner/test_loop.py
  - tests/runner/test_session.py
---

### Goal
The runner records since when its own work between jobs (check-all, the gates, the warm-up) has been running, so Now can show how long.

### Context
Read `.softfield/cards/f33-overview-now-check-all-how-long.md` (D1), `set_activity` and `doing` in `runner/session.py` (their tests in `tests/runner/test_session.py`), `update_run_activity` and the `ALTER TABLE runs ADD COLUMN activity` migration in `runner/metrics.py`, then `LiveRun` and `live_runs` in `factory_dashboard/overview.py`.
- `runs.activity_since`: set with the activity, cleared with it; `doing` restores the earlier activity's `since` along with its words.
- `LiveRun` gains `since` (from `activity_since`).

### Done when
- while check-all runs, `live_runs` returns its run with `since` set to when check-all began; after it, the earlier activity comes back with its own `since`
- with no activity, a run has no `since`
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
