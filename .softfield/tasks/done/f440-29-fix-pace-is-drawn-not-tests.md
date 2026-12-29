---
id: f440-29-fix-pace-is-drawn-not-tests
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 3
depends_on: []
files:
- tests/factory_dashboard/test_meters.py
tests:
- tests/factory_dashboard/test_meters.py
- tests/factory_dashboard/test_planning.py
finding: f440-let-s-find-opportunities-to-reduce-C4978-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f440-16-pace-is-drawn-not-written's tests: Pace-post tests miss exact hover content and old-written-word coverage

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f440-16-pace-is-drawn-not-written.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f440-let-s-find-opportunities-to-reduce-C4978-1, should-fix: in `tests/factory_dashboard/test_meters.py`, line 822.

### Finding
f440-let-s-find-opportunities-to-reduce-C4978-1: Pace-post tests miss exact hover content and old-written-word coverage
> The under/over-pace tests check post position and stripe classes, but do not check that `<span class="pace">` has the exact `title="today's pace: <number>"` required at f440-16. The Room to spare tests at lines 1922-1923 and the Overview equivalent check the title and second line but never verify the points line is absent. They also do not check both pages and Copilot's month for all removed `under pace · today's …` text; only limited sections are checked.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with only tests changed
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1353
gate_failures: []
tokens: 2559156
```
