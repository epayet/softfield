---
id: f265-11-fix-selection-holds-live-parts-tests
milestone: f265-the-factory-now-section-in-planning
agent: lead
difficulty: 3
depends_on: [f265-12-a-click-holds-nothing]
files:
- tests/factory_dashboard/test_projects.py
tests:
- tests/factory_dashboard/test_projects.py
finding: f265-the-factory-now-section-in-planning-C4114-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f265-10-fix-selection-holds-live-parts's tests: The Logs tests do not cover all independent box hold cases

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f265-10-fix-selection-holds-live-parts.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f265-the-factory-now-section-in-planning-C4114-1, should-fix: in `tests/factory_dashboard/test_projects.py`, line 1275.

### Finding
f265-the-factory-now-section-in-planning-C4114-1: The Logs tests do not cover all independent box hold cases
> The tests check a selection inside one box and outside it, but not two open boxes: the test suite must select inside the second box and verify its second lines stay unchanged while the first box still gets new lines. It also lacks browser checks that unsent field text and a page scroll do not block an open box's 5 s tick, as required by the ticket.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass
