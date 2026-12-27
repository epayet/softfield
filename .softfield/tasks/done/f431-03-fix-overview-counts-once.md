---
id: f431-03-fix-overview-counts-once
milestone: f431-clean-ups-from-reviews-6
difficulty: 3
depends_on: []
files:
- factory_dashboard/overview.py
tests:
- tests/factory_dashboard/test_overview.py
- tests/factory_dashboard/test_meters.py
- tests/factory_dashboard/test_app.py
finding: f431-clean-ups-from-reviews-6-C4869-1
---

### Goal
Fix a checkpoint finding on f431-01-overview-counts-once: ready_count excludes every ticket when any running ticketless job exists

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f431-01-overview-counts-once.md`. What it found is under Finding:
- f431-clean-ups-from-reviews-6-C4869-1, blocking: in `factory_dashboard/overview.py`, line 234.

### Finding
f431-clean-ups-from-reviews-6-C4869-1: ready_count excludes every ticket when any running ticketless job exists
> The `NOT IN (SELECT ticket_id ...)` subquery can contain `NULL` for a running ticketless job. In SQLite, `NOT IN` with `NULL` makes the predicate unknown for every ready ticket, so it can report 0 instead of the actual ready count. This breaks the Goal that ready tickets are counted and one ticket is waiting. Use an existence check that does not count `NULL` ticket IDs.

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 536
gate_failures: []
tokens: 404573
```
