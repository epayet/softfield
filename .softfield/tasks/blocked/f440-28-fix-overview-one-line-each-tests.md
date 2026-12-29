---
id: f440-28-fix-overview-one-line-each-tests
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
depends_on: [f440-38-fix-overview-goal-in-its-column]
files:
- tests/factory_dashboard/test_overview.py
tests:
- tests/factory_dashboard/test_overview.py
finding: f440-let-s-find-opportunities-to-reduce-C4973-4
tests_only: true
---

### Goal
Fix a checkpoint finding on f440-13-overview-one-line-each's tests: Overview tests do not verify the merged row layout

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f440-13-overview-one-line-each.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f440-let-s-find-opportunities-to-reduce-C4973-4, should-fix: in `tests/factory_dashboard/test_overview.py`, line 606.

### Finding
f440-let-s-find-opportunities-to-reduce-C4973-4: Overview tests do not verify the merged row layout
> There is no browser assertion that a 300-character goal and a 60-character goal have equal row heights at 390 px, no sideways scrolling, the full goal is the hover title, the goal is ellipsized, or a no-goal ticket has no second line. At-work goals are also not checked to remain single-line. The no-token test only checks for `–` and absence of `0 tokens`; it does not assert `Read · 3 turns` and the exact dash plate.

f440-38 runs first and adds drawn tests of the goal's width, ellipsis and row height to the same file: add only what is still missing. `test_the_overview_queue_goal_stays_one_line_even_when_at_work` only reads the CSS file as text.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with only tests changed
- all gates pass

```yaml
# --- runner ---
result: blocked
reason: tests/factory_dashboard/test_overview.py: 4038 lines, over the limit of 4000; it needs a planned split
```
