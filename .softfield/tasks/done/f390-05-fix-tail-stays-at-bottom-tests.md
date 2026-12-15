---
id: f390-05-fix-tail-stays-at-bottom-tests
milestone: f390-having-the-possibility-to-watch-a
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_stacks_routes.py
tests:
- tests/factory_dashboard/test_stacks_routes.py
finding: f382-on-a-planning-signoff-page-if-C3797-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f390-02-tail-stays-at-bottom-shared's tests: The shared-tail test does not exercise refresh or a scrolled-up owner

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f390-02-tail-stays-at-bottom-shared.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f382-on-a-planning-signoff-page-if-C3797-2, should-fix: in `tests/factory_dashboard/test_stacks_routes.py`, line 721.

### Finding
f382-on-a-planning-signoff-page-if-C3797-2: The shared-tail test does not exercise refresh or a scrolled-up owner
> The test only opens Logs and verifies the initial bottom position. It does not trigger a later refresh, scroll upward, verify the scroll position remains fixed, or test a tail pre box on a page that does not load projects.js. It therefore would not catch the main shared-tail regression.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: tests-fail-on-main)
attempts: 3
tokens: 6757
logs: .softfield/var/runs/20261214-205614/f390-05-fix-tail-stays-at-bottom-tests
```

```yaml
# --- runner ---
result: done
finished_by: lead
```
