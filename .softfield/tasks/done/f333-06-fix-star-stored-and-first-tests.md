---
id: f333-06-fix-star-stored-and-first-tests
milestone: f333-i-would-like-to-star-or
area: factory
difficulty: 5
depends_on: []
files:
- tests/runner/test_dispatch.py
tests:
- tests/runner/test_dispatch.py
- tests/runner/test_requests.py
- tests/runner/test_metrics.py
- tests/factory_dashboard/test_coming.py
finding: f333-i-would-like-to-star-or-P3855-6
tests_only: true
---

### Goal
Fix a checkpoint finding on f333-01-star-stored-and-first-in-line's tests: Dispatch test does not cover setup rows as starred planning rows

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f333-01-star-stored-and-first-in-line.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f333-i-would-like-to-star-or-P3855-6, should-fix: in `tests/runner/test_dispatch.py`, line 464.

### Finding
f333-i-would-like-to-star-or-P3855-6: Dispatch test does not cover setup rows as starred planning rows
> The starred-order test covers planner rows and several non-planning kinds, but it never puts `SETUP` in the starred set. Card D2 and ticket f333-01 explicitly include setup in `PLANNING`; the test must verify a starred setup reply sorts first within the planning part while other line kinds and the fast lane remain unchanged.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: protected-paths)
attempts: 3
tokens: 2100425
logs: .softfield/var/runs/20261215-063907/f333-06-fix-star-stored-and-first-tests
```

```yaml
# --- runner ---
result: done
finished_by: lead
```
