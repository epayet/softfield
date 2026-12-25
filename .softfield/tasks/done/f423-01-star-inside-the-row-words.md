---
id: f423-01-star-inside-the-row-words
milestone: f423-the-starred-jobs-in-queue-page
difficulty: 1
depends_on: []
files:
  - factory_dashboard/templates/queue.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_queue.py
---

### Goal
A starred row on the queue page uses its full width: the ★ sits at the start of the row's words instead of pushing them into the narrow number column.

### Context
Read D1 and "What was found" in `.softfield/cards/f423-the-starred-jobs-in-queue-page.md`.
- In the `row` macro of `factory_dashboard/templates/queue.html`, the `q-star` span is a third child of a `summary` whose grid has two columns (30 px and the rest). Move it into the words' span, after the `now-tag` / `run-tag` and before the project's plate.
- `.q-star` in `factory_dashboard/static/dashboard.css` has a left margin; in front of the words it needs its space on the right instead. The grid rule doesn't change.
- The page's script finds the words with `summary > span:last-child`: the words' span must stay the last child.
- Extend `test_only_a_starred_threads_reply_rows_wear_the_star_in_its_own_project` in `tests/factory_dashboard/test_queue.py`, or add a test beside it that uses the same rows.

### Done when
- a starred row's `summary` has exactly two direct children, the number and the words, as an unstarred row's has
- the ★ is inside the words, before the project's plate and the job's name, with a space between them
- a starred row at work shows its "Working now" tag first, then the ★, in the list and on the Working now plate
- unstarred rows are unchanged
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 948
gate_failures: []
tokens: 812223
```
