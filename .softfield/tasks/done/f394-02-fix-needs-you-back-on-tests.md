---
id: f394-02-fix-needs-you-back-on-tests
milestone: f394-needs-you-should-probably-be-at
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_overview.py
tests:
- tests/factory_dashboard/test_overview.py
finding: f394-needs-you-should-probably-be-at-P3891-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f394-01-needs-you-back-on-top's tests: The F394 tests verify section presence and order, but not the layout and frame requirements.

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f394-01-needs-you-back-on-top.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f394-needs-you-should-probably-be-at-P3891-1, should-fix: in `tests/factory_dashboard/test_overview.py`, line 99.

### Finding
f394-needs-you-should-probably-be-at-P3891-1: The F394 tests verify section presence and order, but not the layout and frame requirements.
> The order test only extracts `<section id>` values, so it does not check that `#live-needs-you` is structurally before the Now/Queue row, that `#needs-you` has exactly `panel needs` and not `calm`, or that the panel uses the hazard frame. The empty test checks for absent content, but not that `#live-needs-you` is CSS-hidden, Now is the first visible section, or there is no grid gap above it. These omissions let incorrect placement, a retained `calm` class, or an empty grid item pass. They break the ticket's Done when requirements for the visual panel, empty state, and no-gap behavior.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 776
gate_failures: []
tokens: 769386
```
