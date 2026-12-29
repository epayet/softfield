---
id: f33-02-now-estimate
agent: lead
milestone: f33-overview-now-check-all-how-long
depends_on: [f33-01-activity-clock]
difficulty: 3
files:
  - factory_dashboard/overview.py
  - factory_dashboard/templates/_partials/running.html
tests:
  - tests/factory_dashboard/test_overview.py
---

### Goal
Now says how long the work it shows has been running, for a job and for the runner's own work between jobs (check-all, the gates).

### Context
Read `.softfield/cards/f33-overview-now-check-all-how-long.md` (D2), `factory_dashboard/templates/_partials/running.html` (Now), then `running_jobs`, `LiveRun` and `live_runs` in `factory_dashboard/overview.py`.
- Each card in Now, a job's or a run's, shows "Running for <time>", its only line about timing. A job's card has it in place of "Elapsed"; a run's counts from `LiveRun.since`.
- A run that holds ("paused by you") or waits for Claude's limit shows no such line.

### Done when
- with check-all running for 2 min, Now shows "Running for" with 2 min
- a job's card shows "Running for" with the time since the job started
- a run that is paused by you, or waits for Claude's limit, shows no "Running for"
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
