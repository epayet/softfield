---
id: f440-33-fix-jobs-list-tests-again
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 3
depends_on: []
files:
  - tests/factory_dashboard/test_jobs.py
tests:
  - tests/factory_dashboard/test_jobs.py
finding: f440-let-s-find-opportunities-to-reduce-C2
tests_only: true
agent: lead
---

### Goal
The Jobs list's tests check every option of each filter list, and that only the failed check's row names a check.

### Context
A checkpoint on `.softfield/tasks/done/f440-19-fix-jobs-list-tests.md` found two of its Done when lines unmet: change only tests. The list macro is `factory_dashboard/templates/_partials/pick.html`, its values `def filter_options` in `factory_dashboard/jobs.py`, the outcome cell in `factory_dashboard/templates/jobs.html`.
- `test_jobs_page_has_select_filters` asserts only that the first option is empty. A list with no values, or with nothing selected after filtering, passes.
- `test_failed_attempt_shows_failed_gate_name` asserts `"tests" not in text or "failed" in text` for the other rows, so another failed row naming a check passes. It also passes if the failed job's row is never seen.
- The check's name is the `<span class="sub">` after the red pill.

### Done when
- each of the Agent, Role and Outcome lists is asserted as a whole list of its options, in order, "any" first
- with a filter chosen in each of the three, that option is the only one selected in its list
- exactly one row of the list has a check's name after its pill: the failed job's, and it reads "tests" after a red "failed" pill
- the listed `tests:` pass, with only tests changed
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
