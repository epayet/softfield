---
id: f374-02-fix-drop-dead-button-rules-tests
milestone: f374-simpler-in-factory-dashboard-static-dashboard
difficulty: 1
depends_on: []
files:
- tests/factory_dashboard/test_proposal.py
tests:
- tests/factory_dashboard/test_proposal.py
finding: f374-simpler-in-factory-dashboard-static-dashboard-P3523-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f374-01-drop-dead-button-rules's tests: Disabled-style test misses several required invariants

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f374-01-drop-dead-button-rules.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f374-simpler-in-factory-dashboard-static-dashboard-P3523-1, should-fix: in `tests/factory_dashboard/test_proposal.py`, line 335.

### Finding
f374-simpler-in-factory-dashboard-static-dashboard-P3523-1: Disabled-style test misses several required invariants
> The Done when requires both buttons to be disabled and the first button to use dashed, transparent, muted styling. The test does not assert #approve-plan or #approve-first-button is disabled, does not verify that color or backgroundColor are muted/transparent rather than merely equal, and does not verify the exact muted and transparent computed values. It also only asserts border style dashed for the first button after comparing it with plan. It could pass while the shared disabled styling or disabled state is wrong.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 700
gate_failures: []
tokens: 810547
```
