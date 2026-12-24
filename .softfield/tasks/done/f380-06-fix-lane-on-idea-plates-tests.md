---
id: f380-06-fix-lane-on-idea-plates-tests
milestone: f380-i-want-to-be-able-to-6
agent: lead
area: factory
difficulty: 3
depends_on: []
files:
- tests/factory_dashboard/test_thread.py
tests:
- tests/factory_dashboard/test_thread.py
finding: f380-i-want-to-be-able-to-6-C4133-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f380-05-fix-lane-on-idea-plates-tests's tests: Lane payload and off-state tests remain fragment checks

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f380-05-fix-lane-on-idea-plates-tests.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f380-i-want-to-be-able-to-6-C4133-1, should-fix: in `tests/factory_dashboard/test_thread.py`, `test_pressing_build_fast_lane_sends_lane_true` and the other tests the finding names (the F380 section; `_plants` and `_sheet` come from `tests/factory_dashboard/test_sheet.py`).

### Finding
f380-i-want-to-be-able-to-6-C4133-1: Lane payload and off-state tests remain fragment checks
> The lane tests still do not compare the complete posted value. test_pressing_build_fast_lane_sends_lane_true checks only lane/build, test_pressing_ask_fast_lane_sends_lane_true checks only lane/ask, and test_edit_first_with_lane_sends_edited_words checks only text/lane. Wrong text, area, or from fields and extra or missing keys can pass. test_the_lane_switch_off_leaves_the_plate_as_today correctly checks absence of lane but does not verify the complete off-state payload, text, area, from, ask, or build fields. These tests must assert exact dictionaries and exact line content as required by f380-05-fix-lane-on-idea-plates-tests.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
