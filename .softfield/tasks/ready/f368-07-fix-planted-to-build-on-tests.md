---
id: f368-07-fix-planted-to-build-on-tests
milestone: f368-show-planted-to-build-on-the
agent: lead
area: factory
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_board.py
- tests/factory_dashboard/test_card.py
tests:
- tests/factory_dashboard/test_board.py
- tests/factory_dashboard/test_card.py
finding: f368-show-planted-to-build-on-the-C3518-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f368-04-fix-planted-to-build-on-tests's tests: Tests still miss mixed/full-key normalization and exact milestone rendering assertions

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f368-04-fix-planted-to-build-on-tests.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f368-show-planted-to-build-on-the-C3518-2, should-fix: in `tests/factory_dashboard/test_board.py`, line 1269.

### Finding
f368-show-planted-to-build-on-the-C3518-2: Tests still miss mixed/full-key normalization and exact milestone rendering assertions
> In `test_board.py`, the seed uses only lowercase short keys, so the test does not prove that full or mixed-case thread keys normalize to short lower-case keys. In `test_card.py`, the hand-approved test searches only the opening header tag and therefore cannot detect a tag later in the header; the built-page test only checks presence rather than exact placement after the keys; and the stripe test checks offsets but not `height: 6px` and `background: var(--stripe)`. These checks can remain green despite wrong content or rendering.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass
