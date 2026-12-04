---
id: f314-06-fix-own-reading-not-ran-since
milestone: f314-if-copilot-has-pacing-logic-it
difficulty: 2
depends_on: []
files:
  - factory_dashboard/overview.py
tests:
  - tests/factory_dashboard/test_overview.py
finding: checkpoint-20261204-030027-1
---

### Goal
Copilot's month meter says "ran since, but couldn't be read" only when a job really ran without a new reading, never right after the job that made the latest reading.

### Context
f314-05 added `RAN_SINCE` in `_agent_allowances` (`factory_dashboard/overview.py`), counting Copilot jobs with `ended > ` the latest reading's `at`. In the runner, a job records its own reading before its end: `_record_readings` (`runner/session.py`, line ~1500, `at = now()`) runs before `metrics.finish_job(..., ended=now().isoformat())` (line ~1598). So the job that produced the latest reading always has `ended` a little after that reading's `at`, and today the meter says "Copilot ran 1 times since, but its usage couldn't be read" after every good reading, which also hides the percentage's rate line. f314-05's tests missed it because their job ended hours after the reading and started before it. The words also say "1 times".

### Done when
- a Copilot job that started before the latest reading and ended after it (the job that made the reading) doesn't count: the meter shows the reading as before, with its rate line when the reading is fresh
- a Copilot job that started after the latest reading counts; with no reading at all, every Copilot job counts, as now
- one job reads "Copilot ran 1 time since, but its usage couldn't be read"; two or more say "times"
- the listed `tests:` pass, and fail without the change; f314-05's two tests still pass with their fixtures moved so the job starts after the reading

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2671
gate_failures: []
tokens: 2576401
```
