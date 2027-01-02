---
id: f431-04-fix-overview-counts-once-tests
milestone: f431-clean-ups-from-reviews-6
difficulty: 3
depends_on: []
files:
- tests/factory_dashboard/test_overview.py
tests:
- tests/factory_dashboard/test_overview.py
- tests/factory_dashboard/test_meters.py
- tests/factory_dashboard/test_app.py
finding: f431-clean-ups-from-reviews-6-C4869-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f431-01-overview-counts-once's tests: Copilot unread-run test only checks that a status is present

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f431-01-overview-counts-once.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f431-clean-ups-from-reviews-6-C4869-2, should-fix: in `tests/factory_dashboard/test_overview.py`, line 3389.

### Finding
f431-clean-ups-from-reviews-6-C4869-2: Copilot unread-run test only checks that a status is present
> `test_copilot_runs_with_and_without_reading` at lines 3389 and 3419 asserts only `is not None`; it does not verify exact counts. It must distinguish zero, one, and later-started jobs by checking the exact `Copilot ran 1 time since...` result and ensure a running or pre-reading job is not included.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with only tests changed
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1056
gate_failures: []
tokens: 648041
```
