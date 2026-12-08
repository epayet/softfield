---
id: f358-04-fix-every-request-on-its-tests
milestone: f358-the-queue-page-has-a-couple
area: factory
difficulty: 3
depends_on: []
files:
- tests/factory_dashboard/test_queue.py
tests:
- tests/factory_dashboard/test_queue.py
finding: f355-the-queue-page-put-jobs-go-C3411-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f358-01-every-request-on-its-way's tests: Pending tests do not verify D2 content or change behavior

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f358-01-every-request-on-its-way.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f355-the-queue-page-put-jobs-go-C3411-2, should-fix: in `tests/factory_dashboard/test_queue.py`, line 744.

### Finding
f355-the-queue-page-put-jobs-go-C3411-2: Pending tests do not verify D2 content or change behavior
> The WAY-membership test only checks that constants appear as keys, and the done/dismissed test only counts kinds. They do not verify exact `what`, `becomes`, `joins`, and `link` values; oldest-first ordering; plant `ask`/`build`; card keys/titles; proposal or new-project names; change tags and target disappearance; unknown kinds; or cross-project requests.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 806
gate_failures: []
tokens: 814120
```
