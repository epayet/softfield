---
id: f359-04-fix-edit-a-message-again-tests
milestone: f359-i-can-only-edit-ideas-i
difficulty: 1
depends_on: []
files:
- tests/factory_dashboard/test_thread.py
tests:
- tests/factory_dashboard/test_thread.py
finding: f359-i-can-only-edit-ideas-i-P3455-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f359-02-edit-a-message-again's tests: Coverage stops after one edit; it does not verify a second edit

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f359-02-edit-a-message-again.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f359-i-can-only-edit-ideas-i-P3455-2, should-fix: in `tests/factory_dashboard/test_thread.py`, line 1828.

### Finding
f359-i-can-only-edit-ideas-i-P3455-2: Coverage stops after one edit; it does not verify a second edit
> The thread tests verify Edit and Cancel for a single on-the-way edit, but do not save a second edit and assert that the second saved text replaces the first and remains editable. This leaves the repeated-edit behavior in the Done when untested: "keeps its Edit button after a saved edit, so it can be edited again."

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 439
gate_failures: []
tokens: 404099
```
