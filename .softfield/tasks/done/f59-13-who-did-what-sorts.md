---
id: f59-13-who-did-what-sorts
milestone: f59-periodic-review-of-the-factory
difficulty: 3
depends_on: [f59-12-shorter-report]
files:
  - factory_dashboard/reports.py
  - factory_dashboard/templates/reports.html
  - factory_dashboard/static/reports.js
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/factory_dashboard/test_reports.py
---

### Goal
Who did what on the Reports page can be sorted by any column, most dollars first by default (F59 D16).

### Context
- The picture to build: `.softfield/cards/f59-mockup/reports-v2.html`, Proposed, Who did what (its script shows the behaviour).
- `who_did_what` in `factory_dashboard/reports.py` returns the rows by agent then role; make it most dollars first, then by agent and role, so the page without a script shows the default order.
- Each heading becomes a button; pressing it sorts by that column (numbers most first, names A to Z), pressing it again flips the order. The sorted heading carries `aria-sort` and a mark, and a line above the table says what it is sorted by ("Sorted by dollars, most first · tap a heading to sort by it, again to flip"). No reload.
- The script goes in `factory_dashboard/static/reports.js` (f59-07 made it). Each numeric cell carries its raw value in a `data-v` attribute so the sort doesn't parse "$182.30".
- No test runs `factory_dashboard/static/reports.js` yet: f59-07's only check that the page loads it. `open_page` in `tests/factory_dashboard/conftest.py` serves the page and its script to a real browser; `test_on_a_phone_only_the_table_scroll_sideways` in `tests/factory_dashboard/test_reports.py` uses it.

### Done when
- the page lists the rows most dollars first, with the line saying so
- the headings are buttons carrying their column, and the cells their raw values, for the script to sort by
- in a browser, pressing a heading reorders the rows and changes the line and `aria-sort`; pressing it again flips them
- in a browser, choosing another week in the select box opens that week's page, in the same scope (f59-07's behaviour, untested until now)
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2858
gate_failures: []
tokens: 4066006
```
