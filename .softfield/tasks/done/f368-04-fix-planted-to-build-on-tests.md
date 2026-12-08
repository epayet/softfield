---
id: f368-04-fix-planted-to-build-on-tests
milestone: f368-show-planted-to-build-on-the
area: factory
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_board.py
- tests/factory_dashboard/test_milestones.py
tests:
- tests/factory_dashboard/test_board.py
- tests/factory_dashboard/test_milestones.py
finding: f368-show-planted-to-build-on-the-P3514-2, f368-show-planted-to-build-on-the-P3514-3
tests_only: true
---

### Goal
Fix 2 checkpoint findings on f368-01-planted-to-build-on-the-card-page's tests: Built-key test asserts incorrect bug inclusion and lacks normalization coverage; Card-page tests omit the hand-approved case and exact rendering checks

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f368-01-planted-to-build-on-the-card-page.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f368-show-planted-to-build-on-the-P3514-2, should-fix: in `tests/factory_dashboard/test_board.py`, line 1269.
- f368-show-planted-to-build-on-the-P3514-3, should-fix: in `tests/factory_dashboard/test_milestones.py`, line 610.

### Finding
f368-show-planted-to-build-on-the-P3514-2: Built-key test asserts incorrect bug inclusion and lacks normalization coverage
> The test expects bug-02-stale in the set, contradicting D1's 'Bugs are never marked.' It must instead exclude bugs and verify full or mixed-case thread keys are normalized to short lower-case keys.

f368-show-planted-to-build-on-the-P3514-3: Card-page tests omit the hand-approved case and exact rendering checks
> The tests only prove tag text and one built class are present. They do not check a hand-approved milestone has neither, nor that the tag follows the keys and the 6 px var(--stripe) band spans the card head.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 856
gate_failures: []
tokens: 760566
```
