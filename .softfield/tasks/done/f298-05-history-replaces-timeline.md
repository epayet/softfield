---
id: f298-05-history-replaces-timeline
milestone: f298-after-the-queue-page-i-want
difficulty: 3
depends_on: [f298-03-start-plate]
files:
  - factory_dashboard/app.py
  - factory_dashboard/history.py
  - factory_dashboard/templates/base.html
  - factory_dashboard/static/charts.js
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_history.py
agent: lead
commands: [rm factory_dashboard/timeline.py, rm factory_dashboard/templates/timeline.html, rm tests/factory_dashboard/test_timeline.py]
area: factory
---

## Goal
The History page takes the Timeline page's place: `/timeline` sends to `/history`, and the Timeline's module, template, chart and tests go.

## Context
- Read `.softfield/cards/f298-after-the-queue-page-i-want.md`, D7.
- Remove `factory_dashboard/timeline.py`, `factory_dashboard/templates/timeline.html` and `tests/factory_dashboard/test_timeline.py`; its router is included in `factory_dashboard/app.py`.
- The Timeline chart's code in `factory_dashboard/static/charts.js` (`data-chart="timeline"`) and any Timeline-only rules in `factory_dashboard/static/dashboard.css` go with it.
- The menu in `factory_dashboard/templates/base.html` lists Timeline with "the jobs along the day"; it becomes History, "what ran, in order, and why".

## Done when
- `GET /timeline` (with or without `project`) redirects to `/history`, keeping `project`.
- The menu shows History where Timeline was; no page links to `/timeline`.
- No code, template, chart or test of the Timeline page is left.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
