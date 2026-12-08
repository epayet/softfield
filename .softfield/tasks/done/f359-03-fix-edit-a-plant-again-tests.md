---
id: f359-03-fix-edit-a-plant-again-tests
milestone: f359-i-can-only-edit-ideas-i
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_coming.py
tests:
- tests/factory_dashboard/test_coming.py
finding: f359-i-can-only-edit-ideas-i-P3455-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f359-01-edit-a-plant-again's tests: Two-edit coverage does not cover titled plants

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f359-01-edit-a-plant-again.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f359-i-can-only-edit-ideas-i-P3455-1, should-fix: in `tests/factory_dashboard/test_coming.py`, line 900.

### Finding
f359-i-can-only-edit-ideas-i-P3455-1: Two-edit coverage does not cover titled plants
> The two-edit test uses only one-box text edits. It does not verify that a titled plant shows and opens with the second edit's title and thoughts, as required by: "a plant with two edits on its way shows the later edit's title and words".

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 606
gate_failures: []
tokens: 771050
```
