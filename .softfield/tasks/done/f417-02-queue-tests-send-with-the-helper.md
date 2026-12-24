---
id: f417-02-queue-tests-send-with-the-helper
milestone: f417-clean-ups-from-reviews-2
area: factory
difficulty: 1
tests_only: true
depends_on: []
files:
  - tests/factory_dashboard/test_queue.py
tests:
  - tests/factory_dashboard/test_queue.py
---

### Goal
Two tests in `tests/factory_dashboard/test_queue.py` send their requests with the file's own `_asked` helper, and lose the set-up they don't use.

### Context
All in `tests/factory_dashboard/test_queue.py`. The file is long: go to these places by line or name, don't read it whole.
- `def _asked` (line 886) stores requests as (kind, subject, value) and returns their ids, for one project a call; `def _pending` (line 904) reads them back, oldest first in the order they were sent.
- `test_done_and_dismissed_requests_never_show` (line 1124) and `test_cross_project_requests_show_their_own_project_names` (line 1153): the two to change. Neither opens a page, so neither needs `serve` or `store(db_path)`.
- The example to follow: `test_a_change_to_a_request_already_applied_shows_nothing` (line 1079). It sends with `_asked`, then opens the database only to finish the request.

### Done when
- `test_done_and_dismissed_requests_never_show` sends its three plants in one `_asked` call and opens the database only for `finish_request` and `dismiss_request`; it still asserts that the open plant, "Plant · test", is the only row
- `test_cross_project_requests_show_their_own_project_names` sends a plant from `PROJECT`, then an approve_plan on "f99" from `OTHER`, with two `_asked` calls, and reads them with `_pending`; it still asserts exactly two rows, in that order, each with its own project and kind
- neither test takes `serve` or calls `store`
- both keep their names, and no other test or helper changes
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 529
gate_failures: []
tokens: 170990
```
