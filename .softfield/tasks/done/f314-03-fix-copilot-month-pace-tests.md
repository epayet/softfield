---
id: f314-03-fix-copilot-month-pace-tests
milestone: f314-if-copilot-has-pacing-logic-it
difficulty: 3
depends_on: []
files:
- tests/factory_dashboard/test_overview.py
tests:
- tests/factory_dashboard/test_overview.py
finding: f294-this-was-a-suggestion-card-is-C3041-1
tests_only: true
---

### Goal
Fix a checkpoint finding on f314-01-copilot-month-pace's tests: Copilot at-this-rate test checks only a prefix

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f314-01-copilot-month-pace.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f294-this-was-a-suggestion-card-is-C3041-1, should-fix: in `tests/factory_dashboard/test_overview.py`, line 1640.

### Finding
f294-this-was-a-suggestion-card-is-C3041-1: Copilot at-this-rate test checks only a prefix
> The test at `test_copilots_month_shows_at_this_rate` only asserts that text starts with "at this rate: "; it does not verify exact forecast words, `rate_out`, or the ghost's `ahead` value. This weakly permits incorrect projected-out/lasting text and ghost width. The ticket requires the month row to have content from `allowance.MONTH`, not merely any line beginning with the phrase.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 566
gate_failures: []
tokens: 531235
```
