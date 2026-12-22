---
id: f59-16-fix-who-did-what-sorts
milestone: f59-periodic-review-of-the-factory
difficulty: 3
depends_on: [f59-13-who-did-what-sorts]
files:
  - factory_dashboard/static/reports.js
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/factory_dashboard/test_reports.py
finding: f59-cp5
---

### Goal
The sorted heading's mark in Who did what points the way the rows are sorted, and the browser tests of `factory_dashboard/static/reports.js` fail when the script does nothing (F59 D16).

### Context
- The mark: `.report-who th[aria-sort] button::after` in `factory_dashboard/static/dashboard.css` draws ▼ whatever the order, so after a second press the line says "least first" beside a ▼. The mock-up has the same slip; don't follow it there.
- The keyboard: `.report-who th button { all: unset; … }` also removes the outline the page's `:focus-visible` rule draws, so tabbing to a heading shows nothing.
- `window.__reportsSort` at the end of `factory_dashboard/static/reports.js` is there only for the tests. Remove it; the tests read what the owner sees instead.
- `test_changing_the_week_select_navigates` in `tests/factory_dashboard/test_reports.py` can't fail: the two charts it waits for after choosing a week are already drawn on the page it started from, and it never reads the address.
- `test_tapping_a_heading_sorts_by_it` checks only that some heading has `aria-sort`, which is true before the press.
- Both sort tests press with `button.click()` inside `page.evaluate`; use `page.click`, as a person would. No test presses a text column (Agent, Job).
- Navigation in a browser test: copy a `with page.expect_navigation():` use in `tests/factory_dashboard/test_board.py`.

### Done when
- in a browser, the sorted heading's mark is ▼ when descending and ▲ when ascending (read with `getComputedStyle(button, "::after").content`)
- in a browser, a heading reached with the Tab key has a visible outline
- pressing Jobs puts `aria-sort="descending"` on Jobs and on no other heading; pressing it again makes it `ascending`, with the rows and the line flipped
- pressing Agent sorts A to Z and the line says "Sorted by agent, A to Z"; pressing it again says "Z to A"
- from `/reports/2026-10-19` with a project's scope, choosing the week of 12 Oct opens that week's page: the address is that option's own value, the scope is still in it, and the select shows the week of 12 Oct
- `__reportsSort` is nowhere in `factory_dashboard/` or `tests/`
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1651
gate_failures: []
tokens: 3352024
```
