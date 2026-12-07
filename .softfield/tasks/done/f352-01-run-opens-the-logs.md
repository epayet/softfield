---
id: f352-01-run-opens-the-logs
milestone: f352-on-the-projects-page-open-the
difficulty: 2
files:
  - factory_dashboard/templates/_partials/app_row.html
  - factory_dashboard/static/projects.js
tests:
  - tests/factory_dashboard/test_projects.py
---

### Goal
On the Projects page, pressing an app's Run opens its Logs box under the row at once, so the owner sees the build start without pressing Logs too.

### Context
Read "Expected outcome", "Done when" and D1–D3 in `.softfield/cards/f352-on-the-projects-page-open-the.md`. Then the row in `factory_dashboard/templates/_partials/app_row.html` (its Run button, the Logs button and the `.tail` box under the row) and the last block of `factory_dashboard/static/projects.js` ("An app's Logs (F284 D7)"), which this extends.
- Run gets `data-opens-tail="tail-{{ row.name | lower }}"`. Nothing else in the row changes.
- In projects.js, a click on `[data-opens-tail]` opens that box if it is hidden (never closes it), then `sync()` and `htmx.trigger(pre, "tail-open")`, as a Logs press does: put those steps in one function both use.
- The browser test follows `test_logs_open_and_close_in_the_plate_and_stay_open_through_the_rows_refresh` in `tests/factory_dashboard/test_projects.py` (its `page.clock`, `open_page`, `poll`, `_busy` and the `docker` fake). If the real `/projects/<name>/run` would start anything beyond the fake, answer it with `page.route` returning the busy row the page itself serves.

### Done when
- in the browser, with the app stopped, one press of Run shows `#tail-<name>` visible, its Logs button reads "Logs ▾" with `aria-expanded="true"`, and the box asked for `/logs/tail`
- once the row is busy, the build's lines (written as `_busy` does) show in the box after one poll, with no other press
- a box already open stays open when Run is pressed; Logs still opens and closes it; the row's HTML carries `data-opens-tail` on Run only (not on Stop or Open)
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2327
gate_failures: []
tokens: 3396540
```
