---
id: f440-26-fix-board-says-it-once-tests
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
depends_on: [f440-36-fix-harvested-cards-no-meter]
files:
- tests/factory_dashboard/test_board.py
tests:
- tests/factory_dashboard/test_board.py
finding: f440-let-s-find-opportunities-to-reduce-C4973-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f440-12-board-says-it-once's tests: Board tests miss several merged-ticket outcomes

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f440-12-board-says-it-once.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- A harvested card shows no bar and no count (f440-36): the "0 of 2 tickets" case is a card in an earlier stage.
- f440-let-s-find-opportunities-to-reduce-C4973-2, should-fix: in `tests/factory_dashboard/test_board.py`, line 1243.

### Finding
f440-let-s-find-opportunities-to-reduce-C4973-2: Board tests miss several merged-ticket outcomes
> The tests do not create or assert a card with no completed tickets, including an empty bar plus `0 of 2 tickets`. They also do not assert that a ripe card has no action line, and the closed-fold test does not assert absence of the `open` attribute or that the two links are outside the fold.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with only tests changed
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1103
gate_failures: []
tokens: 1290321
```
