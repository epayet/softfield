---
id: f380-05-fix-lane-on-idea-plates-tests
milestone: f380-i-want-to-be-able-to-6
area: factory
difficulty: 3
depends_on: []
files:
- tests/factory_dashboard/test_thread.py
tests:
- tests/factory_dashboard/test_thread.py
finding: f380-i-want-to-be-able-to-6-C4130-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f380-03-lane-on-idea-plates's tests: Tests check lane presence and fragments instead of full behavior

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f380-03-lane-on-idea-plates.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f380-i-want-to-be-able-to-6-C4130-2, should-fix: in `tests/factory_dashboard/test_thread.py`, line 1684.

### Finding
f380-i-want-to-be-able-to-6-C4130-2: Tests check lane presence and fragments instead of full behavior
> The tests do not verify the lane buttons' required `<i>` stripe or computed visual state. They inspect payload fragments rather than the exact posted value, so an incorrect text, area, from, ask/build field, or extra lane key can pass. The off-state test does not assert that no `lane` key is stored. The 390px test checks `body.bounding_box().width` instead of `document.documentElement.scrollWidth`, and the on-its-way assertion uses substring containment rather than exact line content.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 633
gate_failures: []
tokens: 757798
```
