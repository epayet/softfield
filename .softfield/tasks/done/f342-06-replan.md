---
id: f342-06-replan
agent: lead
milestone: f342-split-tests-factory-dashboard-test-milestones
difficulty: 3
depends_on: [f342-05-conftest-keeps-the-shared]
files:
  - .softfield/cards/f342-split-tests-factory-dashboard-test-milestones.md
  - runner/instructions/author/known-range.md
  - runner/instructions/task-writing.md
  - .softfield/developer.md
tests:
  - tests/runner/test_tasks.py
---

### Goal
After the split, ready tickets that were the lead's only for spanning `factory_dashboard/milestones.py` and `factory_dashboard/thread.py` go to the developer, and the card doc says what was built against D1.

### Context
Read D1 and D6 in `.softfield/cards/f342-split-tests-factory-dashboard-test-milestones.md`, and F143 D6 with its replan log in `.softfield/cards/f143-split-test-planning-py-by-page.md` (the example to follow).
- Every ticket in `.softfield/tasks/ready/` with `agent: lead` whose `files:` name `factory_dashboard/milestones.py`, `factory_dashboard/thread.py` or their tests: after the split, does it touch one module of D1, its test file and its template, at difficulty 4 or less, with no protected path? Then remove `agent: lead`. Otherwise leave it and say why.
- If the routing lines in `runner/instructions/author/known-range.md` or `runner/instructions/task-writing.md` list the planning modules by name, add D1's new ones; change nothing else there.
- D5 for f342-05's conftest move (`git log -1 --stat` shows its commit): Grep `.softfield/tasks/ready/`, `.softfield/tasks/later/` and `.softfield/developer.md` for each fixture or writer it moved, and point them at its new test file.
- `f380-06-fix-lane-on-idea-plates-tests` names a line number of `tests/factory_dashboard/test_thread.py`, which the moves shift: name the test at that line instead (`git log -S` or the F380 section tells which).
- Sizes are measured here, not enforced (D7): a file of D1 over its target gets a line in the log saying what would cut it, and no ticket.
- Log under `## Replan (f342-06, <date>)` in the card doc: each ticket re-routed or left, one line each; each file of D1 with its length against D1's target; and the conftest's length before and after f342-05.

### Done when
- the card doc has the replan log, with every D1 file's length
- no file in `.softfield/tasks/ready/` or `.softfield/tasks/later/`, and no worked example in `.softfield/developer.md`, names a fixture or writer f342-05 moved beside `tests/factory_dashboard/conftest.py`
- each re-routed ticket names one D1 module, its test file and its template only, and passes pre-flight (`uv run pytest -q tests/runner/test_tasks.py`)
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
