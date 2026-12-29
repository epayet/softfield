---
id: f440-30-fix-short-times-tests-tests
milestone: f440-let-s-find-opportunities-to-reduce
agent: lead
difficulty: 2
depends_on: []
files:
- tests/factory_dashboard/test_queries.py
tests:
- tests/factory_dashboard/test_queries.py
finding: f440-let-s-find-opportunities-to-reduce-C4978-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f440-17-fix-short-times-tests's tests: Short-time tests still use substring containment instead of exact rendered content

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f440-17-fix-short-times-tests.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f440-let-s-find-opportunities-to-reduce-C4978-2, should-fix: in `tests/factory_dashboard/test_queries.py`, line 530.

### Finding
f440-let-s-find-opportunities-to-reduce-C4978-2: Short-time tests still use substring containment instead of exact rendered content
> The runs/jobs tests assert that exact-looking strings are present with `in`, rather than extracting and comparing the complete rendered start/end fields. This can pass if output contains extra suffixes or prefixes (for example `09:00:00`) and does not precisely prove `29 Oct 09:00`, `29 Oct 09:30`, or `1 Oct 09:30`. The single-digit test also relies on containment plus leading-zero absence, not exact field content.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with only tests changed
- all gates pass

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
