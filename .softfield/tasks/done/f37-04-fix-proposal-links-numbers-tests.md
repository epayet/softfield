---
id: f37-04-fix-proposal-links-numbers-tests
milestone: f37-in-planning-mode-it-tends-to
difficulty: 3
depends_on: []
files:
- tests/factory_dashboard/test_planning.py
tests:
- tests/factory_dashboard/test_planning.py
finding: f37-in-planning-mode-it-tends-to-C4716-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f37-03-proposal-links-numbers's tests: Proposal link test does not verify the key-point text field

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f37-03-proposal-links-numbers.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f37-in-planning-mode-it-tends-to-C4716-1, should-fix: in `tests/factory_dashboard/test_planning.py`, line 4661.

### Finding
f37-in-planning-mode-it-tends-to-C4716-1: Proposal link test does not verify the key-point text field
> The test extracts only the title HTML and checks card/ticket/ADR links there, but never checks that the separate key-point text uses the same linked and named rendering; a code change could link titles while leaving the text unlinked. It must assert the required links and names in both title and text.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with only tests changed
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 4507
gate_failures: ['task-tests', 'stopped']
tokens: 1376216
```
