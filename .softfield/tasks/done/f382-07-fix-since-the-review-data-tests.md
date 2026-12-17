---
id: f382-07-fix-since-the-review-data-tests
milestone: f382-on-a-planning-signoff-page-if
agent: lead
difficulty: 3
depends_on: []
files:
- tests/factory_dashboard/test_thread.py
tests:
- tests/factory_dashboard/test_thread.py
- tests/factory_dashboard/test_planning.py
finding: f382-on-a-planning-signoff-page-if-C3797-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f382-04-fix-since-the-review-data-tests's tests: Since-review standing and waiting tests remain weak

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f382-04-fix-since-the-review-data-tests.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f382-on-a-planning-signoff-page-if-C3797-1, should-fix: in `tests/factory_dashboard/test_thread.py`, line 3257.

### Finding
f382-on-a-planning-signoff-page-if-C3797-1: Since-review standing and waiting tests remain weak
> Several merged tests use substring checks for answer-only and waiting standing text instead of exact content. The HTML waiting-owner test checks data-waiting and message text but neither exact waiting wording nor the dashed rendered style. It should assert the exact standing sentence and computed dashed line treatment.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
