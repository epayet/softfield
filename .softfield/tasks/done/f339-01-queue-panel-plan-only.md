---
id: f339-01-queue-panel-plan-only
milestone: f339-simpler-once-every-factory-has-a
difficulty: 4
depends_on: []
area: factory
files:
  - factory_dashboard/templates/_partials/queue.html
  - factory_dashboard/overview.py
  - factory_dashboard/app.py
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_app.py
---

### Goal
The Overview's Queue panel shows only the runner's stored plan, and the code that rebuilt the order for its old branch is deleted.

### Context
Read `.softfield/cards/f339-simpler-once-every-factory-has-a.md` (D1–D4) and `def queue` in `factory_dashboard/queue.py`, which already shows `NO_PLAN` when no plan is stored: follow it.
- `factory_dashboard/templates/_partials/queue.html` lines 21–70 are the pre-plan branch: delete them. With no plan stored, the panel says `queue.NO_PLAN`'s words (hand them in as `/queue` does).
- In `factory_dashboard/overview.py`, `_live_context`'s `queue`, `queue_counts`, `lane`, `next`, `passed`, `paused`, `queued_jobs` and `lead_holds` keys feed only that branch: delete them and what builds them (`upcoming`, `free`, `held`, `ends`, `passed`, `counts`), then `fast_lane`, `_held`, `queued_jobs`, `QueuedJob` and `_ProjectLive`'s `lane`, `rest` and `jobs_queued` once nothing uses them. Keep `CANCELLING` and `open_changes` (used by `factory_dashboard/coming.py`, `factory_dashboard/planning.py`, `factory_dashboard/thread.py`).
- `all_done` in `_live_context` and the "Idle: nothing to do" check in `factory_dashboard/app.py` (around line 416) call `queued_jobs`: make them read `metrics.latest_queue_plan` instead, a project having work when a plan line has its `project` (D3).
- Delete the tests of the deleted code in `tests/factory_dashboard/test_overview.py` (the pre-plan Next in line, `fast_lane`, `queued_jobs`, Planning and Plant rows); keep and adapt the stored-plan ones.

### Done when
- with a plan stored, the panel reads as today (count, sentence, Next in line, "The whole queue ›")
- with no plan stored, the panel says "The runner hasn't worked out a plan yet: it does at its next pick." and lists no row
- the top bar says "Idle: nothing to do" while picking only when no running job and no plan line belongs to the project
- `grep -n "queued_jobs\|fast_lane\|QueuedJob" factory_dashboard/` finds nothing
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: ruff)
attempts: 3
tokens: 34190697
logs: .softfield/var/runs/20261204-072208/f339-01-queue-panel-plan-only
```

```yaml
# --- runner ---
result: done
finished_by: lead
```
