---
id: f400-04-fix-the-sign-keeps-its-tests
milestone: f400-pausingthe-runner-on-desktop-stops-showing
area: factory
difficulty: 3
depends_on: []
files:
- tests/factory_dashboard/test_app.py
tests:
- tests/factory_dashboard/test_app.py
finding: f400-pausingthe-runner-on-desktop-stops-showing-P4120-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f400-02-the-sign-keeps-its-place's tests: The sign and tap-preservation tests miss phone, resume, and disabled-style behavior

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f400-02-the-sign-keeps-its-place.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f400-pausingthe-runner-on-desktop-stops-showing-P4120-2, should-fix: in `tests/factory_dashboard/test_app.py`, line 2866.

### Finding
f400-pausingthe-runner-on-desktop-stops-showing-P4120-2: The sign and tap-preservation tests miss phone, resume, and disabled-style behavior
> Ticket f400-02: tests do not tap at 390 px and verify that both `.jobline` and `.on` remain. They check pause sign position once, but do not check Resume’s sign position or the fresh bar’s enabled state/removed aria-disabled state. No test checks the `.sign:disabled` opacity/cursor rule. These are weak content/presence gaps for the Done when requirements.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1231
gate_failures: []
tokens: 2232159
```
