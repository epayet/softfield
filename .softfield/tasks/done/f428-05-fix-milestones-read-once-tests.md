---
id: f428-05-fix-milestones-read-once-tests
milestone: f428-clean-ups-from-reviews-5
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_milestones.py
tests:
- tests/factory_dashboard/test_milestones.py
finding: f428-clean-ups-from-reviews-5-C4724-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f428-02-milestones-read-once's tests: Milestone tests do not pin the one-read refactor

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f428-02-milestones-read-once.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f428-clean-ups-from-reviews-5-C4724-2, should-fix: in `tests/factory_dashboard/test_milestones.py`, line 501.

### Finding
f428-clean-ups-from-reviews-5-C4724-2: Milestone tests do not pin the one-read refactor
> The tests verify trends is called once, but no test proves milestone_rows performs exactly one query on the milestones table and stores the result in one key-indexed row lookup. There is also no assertion that the trend row title and database milestone title are resolved consistently. This leaves the structural requirement and canonical-cell behavior untested.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with only tests changed
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1282
gate_failures: []
tokens: 1586165
```
