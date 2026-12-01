---
id: f294-08-fix-board-without-directions-tests
milestone: f294-this-was-a-suggestion-card-is
difficulty: 1
depends_on: []
files:
- tests/factory_dashboard/test_line.py
tests:
- tests/factory_dashboard/test_line.py
- tests/factory_dashboard/test_board.py
finding: f294-this-was-a-suggestion-card-is-P3045-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f294-04-board-without-directions's tests: The line test does not assert the exact F294 belt label

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f294-04-board-without-directions.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f294-this-was-a-suggestion-card-is-P3045-2, should-fix: in `tests/factory_dashboard/test_line.py`, line 1461.

### Finding
f294-this-was-a-suggestion-card-is-P3045-2: The line test does not assert the exact F294 belt label
> For f294-04, Done when requires the `checks→lead` label to read exactly `failed twice: Sonnet's last try · 3×: escalation`. The current phone test only asserts the short UI label `back to the lead · 5 today`; it never asserts the exact expanded belt label or the required text in `BELT_SAY`.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1316
gate_failures: []
tokens: 1279297
```
