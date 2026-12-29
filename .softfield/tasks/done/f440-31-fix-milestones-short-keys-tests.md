---
id: f440-31-fix-milestones-short-keys-tests
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 3
depends_on: []
files:
  - tests/factory_dashboard/test_milestones.py
tests:
  - tests/factory_dashboard/test_milestones.py
finding: f440-let-s-find-opportunities-to-reduce-C7
tests_only: true
---

### Goal
The Milestones page's tests fail when a chart or the table goes back to a card's long key.

### Context
A checkpoint on `.softfield/tasks/done/f440-08-milestones-short-keys.md` found the code right and two of its tests unable to fail. Change only `tests/factory_dashboard/test_milestones.py`.
- `test_charts_labels_are_short_keys` reads the labels M4 and F1, whose cards have the keys `m4` and `f1`: short already, so the old code, the whole key in capitals, gives the same labels.
- `test_table_shows_short_key_for_long_milestone` looks for the long key in the first row of the table, which is F2's, not F314's. The long key does belong in the F314 row's link, so only the cell's words can be checked.
- A chart draws only a card with a merged ticket: `points` in `factory_dashboard/milestones.py`. `write_fixture` in `tests/factory_dashboard/conftest.py` shows how a merged ticket and its jobs are written. Add the long-key card in the test itself, not in `write_milestones`, which other tests count.

### Done when
- with a card `f314-if-copilot-has-pacing-logic-it` that has a merged ticket, each of the four charts' labels, read as a whole list, holds "F314" beside "M4" and "F1", in the chart's order
- the F314 row's first cell reads exactly "F314", and its link still goes to `/milestones/f314-if-copilot-has-pacing-logic-it`
- each of these assertions would fail if the page printed the whole key in capitals
- the listed `tests:` pass, with only tests changed
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1170
gate_failures: []
tokens: 1342188
```
