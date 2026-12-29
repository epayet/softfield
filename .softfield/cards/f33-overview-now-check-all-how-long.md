# Milestone F33: overview now check-all how long

> **Status: planned** (2026-10-08, with the owner, in the planning room). **State:** ready · **Area:** factory
> Planted by the owner on 2026-10-08.

## Notes
does'nnt say for how long it's been running, but it does with other tasks. it'd be good to have an estimate of how long the currente now task is estimated to be finished, i believe we do that in other places

## Outcome
- Whatever Now shows, a job or the runner's own work between jobs (check-all, the gates, the warm-up), says how long it has been running.
- It doesn't guess how long it has left: such a guess is noise (the owner on F480, 2026-12-29; its D1 and D5).

## Why check-all has no time
- A job is a row in `jobs` with its `started`, so Now shows "Elapsed". Check-all, the gates and the warm-up aren't jobs: the runner only writes its words to `runs.activity` (`set_activity` in `runner/loop.py`), with no start time. So there is nothing to show.

## Decisions
- **D1 The runner records its own work's clock** (lead, `runner/` is protected): when the activity is set, the run stores since when (`runs.activity_since`). Restoring the activity before it restores its `since` too.
- **D2 Now shows how long** (lead): "Running for 3 min", on a job's card and on a run's. A run that holds ("paused by you") or waits for Claude's limit shows no such line.
- **D3 No estimate:** no time left and no usual time, for a job or for the runner's own work, so no history of its spans is kept.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | activity-clock | L | 4 | – | D1: `runs.activity_since` and `LiveRun.since` |
| 02 | now-estimate | L | 3 | 01 | D2: Now's "Running for" line, for jobs and the runner's own work |
