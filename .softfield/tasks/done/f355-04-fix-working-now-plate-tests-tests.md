---
id: f355-04-fix-working-now-plate-tests-tests
milestone: f355-the-queue-page-put-jobs-go
agent: lead
area: factory
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_queue.py
tests:
- tests/factory_dashboard/test_queue.py
finding: f355-the-queue-page-put-jobs-go-C3411-3
tests_only: true
---

### Goal
Fix a checkpoint finding on f355-03-fix-working-now-plate-tests's tests: The fold test does not check full viewport containment

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f355-03-fix-working-now-plate-tests.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f355-the-queue-page-put-jobs-go-C3411-3, should-fix: in `tests/factory_dashboard/test_queue.py`, line 691.

### Finding
f355-the-queue-page-put-jobs-go-C3411-3: The fold test does not check full viewport containment
> The browser wait checks only `b.top >= 0 && b.bottom <= window.innerHeight`. It does not check `b.left >= 0 && b.right <= window.innerWidth`, so a row could remain horizontally outside the 390-pixel viewport while the test passes. The Done when requires `#row-5`'s `bounding_box()` to lie within the viewport in both directions.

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
