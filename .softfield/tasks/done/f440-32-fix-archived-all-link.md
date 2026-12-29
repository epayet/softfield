---
id: f440-32-fix-archived-all-link
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 2
depends_on: []
files:
  - factory_dashboard/templates/planning.html
  - tests/factory_dashboard/test_planning.py
tests:
  - tests/factory_dashboard/test_planning.py
finding: f440-let-s-find-opportunities-to-reduce-C1
---

### Goal
The Planning page's "all N ›" link under Archived shows every archived thread of the same project.

### Context
A checkpoint on `.softfield/tasks/done/f440-11-archived-latest-twenty.md` found the link broken.
- In `factory_dashboard/templates/planning.html`, `q` already starts with `?` (it is `?project=…`, set by `def render` in `factory_dashboard/bar.py`). The link reads `/planning?archived=all{{ q }}#archived`, so it opens `?archived=all?project=coucou`: the project is lost and only 20 rows show.
- `test_the_all_link_opens_the_page_with_archived_all` in `tests/factory_dashboard/test_planning.py` looks for pieces of the address and passes on the broken one. It should follow the link and read the page it gets.
- `_make_archived_threads` there archives every thread at the same time, so "the latest first" is not tested: the 20 rows are only checked by their first link and a prefix.

### Done when
- following the link's own address gives a page of the same project, the Archived fold open, all 21 rows in it and no "the 20 latest show" line
- with 21 threads archived at 21 different times, the 20 rows are asserted as a whole list, latest archived first, and the oldest is the one left out
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 889
gate_failures: []
tokens: 490219
```
