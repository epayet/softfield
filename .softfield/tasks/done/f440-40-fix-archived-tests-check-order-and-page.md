---
id: f440-40-fix-archived-tests-check-order-and-page
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 2
agent: lead
depends_on: []
files:
  - tests/factory_dashboard/test_planning.py
tests:
  - tests/factory_dashboard/test_planning.py
tests_only: true
finding: f440-let-s-find-opportunities-to-reduce-archived-tests
---

### Goal
The tests of the Planning page's Archived list check which twenty threads show, in what order, and what the "all N ›" link opens.

### Context
`.softfield/tasks/done/f440-32-fix-archived-all-link.md` fixed the link, but two of its Done when lines are still untested. Read both in `tests/factory_dashboard/test_planning.py`:
- `_make_archived_threads` archives every thread at the same time (`_at(timedelta(hours=1))`), so `test_the_archived_fold_shows_twenty_rows_and_a_link_when_more_than_twenty` cannot tell "latest archived first" from "highest id first": it checks one link and a prefix.
- `test_the_all_link_opens_the_page_with_archived_all` asserts a status and 21 rows. Its docstring also promises the same project, the fold open and no "the 20 latest show" line; none is asserted.

The order is set by `def archived_lists` in `factory_dashboard/planning_page.py`; the fold and the line are in `factory_dashboard/templates/planning.html`. The app's code is right: change only the test file.

### Done when
- 21 threads are archived at 21 different times, in an order that differs from the order of their ids, and the 20 rows' links are asserted as one whole list, latest archived first, without the oldest
- the followed page is asserted to have the Archived `<details>` open, all 21 rows, no "the 20 latest show" line, and the link's address is asserted to carry `project=` with the test's project
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
