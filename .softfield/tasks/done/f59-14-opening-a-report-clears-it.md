---
id: f59-14-opening-a-report-clears-it
milestone: f59-periodic-review-of-the-factory
difficulty: 4
depends_on: [f59-11-new-report-on-the-desk, f59-13-who-did-what-sorts, f59-16-fix-who-did-what-sorts]
files:
  - factory_dashboard/requests.py
  - factory_dashboard/reports.py
  - factory_dashboard/templates/reports.html
  - factory_dashboard/overview.py
  - factory_dashboard/templates/_partials/needs_you.html
  - tests/factory_dashboard/test_reports.py
  - tests/factory_dashboard/test_requests.py
  - tests/factory_dashboard/test_overview.py
tests:
  - tests/factory_dashboard/test_reports.py
  - tests/factory_dashboard/test_requests.py
  - tests/factory_dashboard/test_overview.py
---

### Goal
A new weekly report shows in Needs you until the owner opens that week on the Reports page, and leaves the desk the moment they do (F59 D14).

### Context
- The picture to build: `.softfield/cards/f59-mockup/reports-v2.html`, Proposed, the Needs you row at the top.
- The runner opens a `report` owner item (subject the Monday, `2026-12-07`) when a report lands, and resolves it on a `read_report` request (f59-11, `READ_REPORT` in `runner/requests.py`). Add `READ_REPORT` to `KINDS` in `factory_dashboard/requests.py`; that file is the worked example for a page that asks the runner.
- Needs you (`factory_dashboard/overview.py`, `factory_dashboard/templates/_partials/needs_you.html`): a `report` item shows "A weekly report is in", "Week of 7 Dec" and a link "Open it" to `/reports/2026-12-07`. While a `read_report` request for its Monday waits for the runner, the item is hidden: the owner's act shows at once (the project's rule).
- The Reports page, showing a week whose `report` item is open (any scope), posts one `read_report` request for that Monday when it loads (htmx `hx-trigger="load"`); with no open item, or one already asked, it posts nothing.

### Done when
- an open `report` item shows in Needs you with its week and a link to it
- opening that week's page posts one `read_report`; opening it again, or another week, posts none
- with that request waiting, Needs you no longer shows the item
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
