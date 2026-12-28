---
id: f440-17-fix-short-times-tests
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_queries.py
tests:
- tests/factory_dashboard/test_queries.py
finding: f428-clean-ups-from-reviews-5-C4724-3
tests_only: true
---

### Goal
Fix a checkpoint finding on f440-01-short-times's tests: Short-time test checks prefixes instead of exact content

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f440-01-short-times.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f428-clean-ups-from-reviews-5-C4724-3, should-fix: in `tests/factory_dashboard/test_queries.py`, line 500.

### Finding
f428-clean-ups-from-reviews-5-C4724-3: Short-time test checks prefixes instead of exact content
> test_the_runs_and_jobs_pages_print_local_times asserts only "29 Oct 09:" and absence of the ISO prefix. It does not verify the exact "29 Oct 09:00"/"29 Oct 09:30" minute, that a day under 10 prints "1 Oct 09:00" with no leading zero, or that an empty time prints nothing. These are explicit Done when requirements and should be checked exactly.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with only tests changed
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2001
gate_failures: []
tokens: 3625906
```
