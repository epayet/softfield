---
id: f340-02-fix-one-route-for-the-tests
milestone: f340-simpler-in-tests-factory-dashboard-test
area: factory
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_app.py
tests:
- tests/factory_dashboard/test_app.py
finding: f340-simpler-in-tests-factory-dashboard-test-P3323-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f340-01-one-route-for-the-pause-tests's tests: Clock installation occurs after the scripted page has opened.

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f340-01-one-route-for-the-pause-tests.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f340-simpler-in-tests-factory-dashboard-test-P3323-1, should-fix: in `tests/factory_dashboard/test_app.py`, line 2765.

### Finding
f340-simpler-in-tests-factory-dashboard-test-P3323-1: Clock installation occurs after the scripted page has opened.
> In the pause and resume stale-live tests, page.clock.install() at lines 2765 and 2799 is after _open_with_bars() calls page.goto(). This weakens deterministic polling coverage and breaks the card's D4 that clock installation stays before the page opens. Ticket f340-01: "No assertion changes; page.clock.install() stays before the page opens."

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 351
gate_failures: []
tokens: 155098
```
