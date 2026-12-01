---
id: f294-07-fix-no-more-directions-tests
milestone: f294-this-was-a-suggestion-card-is
difficulty: 3
depends_on: []
files:
- tests/runner/test_developer_job.py
tests:
- tests/runner/test_developer_job.py
finding: f294-this-was-a-suggestion-card-is-P3045-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f294-03-no-more-directions's tests: Direction-removal test uses source-string presence checks

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f294-03-no-more-directions.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f294-this-was-a-suggestion-card-is-P3045-1, should-fix: in `tests/runner/test_developer_job.py`, line 59.

### Finding
f294-this-was-a-suggestion-card-is-P3045-1: Direction-removal test uses source-string presence checks
> For f294-03, Goal/Done require that a direction neither calls Claude nor repairs/rewrites a ticket. This test checks that no source contains the strings `role="direction"` or `"ticket.md"`, but it does not exercise the behavior or verify that no ticket file is rewritten from a direction. It would miss alternate role syntax or an indirect repair path.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 488
gate_failures: []
tokens: 230657
```
