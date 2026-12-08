---
id: f355-03-fix-working-now-plate-tests
milestone: f355-the-queue-page-put-jobs-go
difficulty: 2
depends_on: []
files:
  - tests/factory_dashboard/test_queue.py
tests:
  - tests/factory_dashboard/test_queue.py
finding: checkpoint-20261208-011255-2
tests_only: true
area: factory
---

### Goal
The Working now plate's tests read as a person checks it: the plate first under the title, the link opens the row's fold and brings the row into view, and no plate when no live job matches a row.

### Context
- f355-02's tests are at the end of `tests/factory_dashboard/test_queue.py`. `test_the_row_link_opens_its_fold_before_scrolling` is full of debug leftovers (a `lit_plan` call, `context`, `q_waits_children`, assertion messages dumping HTML) and stops at "the fold is open": it never checks `#row-5` ends up on screen.
- The page is `factory_dashboard/templates/queue.html`: `#q-now` sits in `.q-top` before `#q-mode` ("What drives the order now"); the link's click runs `openFoldForRow`.
- Follow the at-work tests before them in the same file (`at_work`, `store`, `open_queue`, `is_open`).

### Done when
- the fold test keeps only what a person does: open the page, see the fold closed, press "Row 5 in the queue ↓", then the fold is open and `#row-5`'s `bounding_box()` lies within the viewport (waited for, not a fixed sleep)
- a test asserts `#q-now` comes before `#q-mode` in the page and after the `<h1>`
- a live job on a ticket that is in no row gives no plate
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 658
gate_failures: []
tokens: 933399
```
