---
id: f347-02-fix-projects-script-in-one-tests
milestone: f347-simpler-in-factory-dashboard-templates-projects
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_projects.py
tests:
- tests/factory_dashboard/test_projects.py
finding: f347-simpler-in-factory-dashboard-templates-projects-P3326-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f347-01-projects-script-in-one-file's tests: The listener guard test checks source text, not the bubbled-request behavior

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f347-01-projects-script-in-one-file.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f347-simpler-in-factory-dashboard-templates-projects-P3326-1, should-fix: in `tests/factory_dashboard/test_projects.py`, line 695.

### Finding
f347-simpler-in-factory-dashboard-templates-projects-P3326-1: The listener guard test checks source text, not the bubbled-request behavior
> This test only searches the JavaScript for the guard string. It should trigger a nested request poll whose event bubbles through the start form, then verify that it does not append a duplicate plate or alter the form submission. The suite also lacks a regression check for the card’s structural requirements: no inline script in projects.html and the two external scripts in the required order.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1181
gate_failures: []
tokens: 983865
```
