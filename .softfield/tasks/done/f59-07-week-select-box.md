---
id: f59-07-week-select-box
milestone: f59-periodic-review-of-the-factory
difficulty: 3
depends_on: [f59-06-reports-one-pass]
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
On the Reports page the week is chosen in one select box with previous and next beside it, in place of the strip of weeks (F59 D11).

### Context
- The picture to build: `.softfield/cards/f59-mockup/reports-v2.html`, Proposed, the box under the title.
- Today: `strip` in `_page` in `factory_dashboard/reports.py`, the `report-strip` nav in `factory_dashboard/templates/reports.html`, and the `.report-strip` rules in `factory_dashboard/static/dashboard.css`.
- One option per week, newest first, its value the week's address (`href` in `_page`, scope kept). Words: the running week "This week, so far · from 14 Dec"; a week with a written report "Week of 7 Dec · report"; any other "Week of 16 Nov". The shown week is selected.
- "‹ 30 Nov" before the box goes to the week before, "14 Dec ›" after it to the week after; each is left out where there is none.
- Choosing an option opens its address: a few lines in a new `factory_dashboard/static/reports.js`, loaded by the page; follow `factory_dashboard/static/idea.js` for a page's own static script. No inline script.
- Remove the strip, its CSS and `NO_READ_TAG` ("read written" and "numbers only" go from the page).

### Done when
- the page shows one select box listing every week, the shown one selected, with the words above
- previous and next open the weeks either side; the oldest week has no previous, the running week no next
- no "read written" and no strip are left on the page
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 4840
gate_failures: ['task-tests', 'stopped']
tokens: 5687421
```
