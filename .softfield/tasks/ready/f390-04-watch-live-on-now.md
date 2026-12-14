---
id: f390-04-watch-live-on-now
milestone: f390-having-the-possibility-to-watch-a
difficulty: 1
depends_on: [f390-03-live-box-on-the-job-page]
files:
  - factory_dashboard/templates/_partials/running.html
tests:
  - tests/factory_dashboard/test_overview.py
---

## Goal
The Overview's Now plate links a running job as "Watch live ›", to the Live panel on its page (F390 D6).

## Context
- `.softfield/cards/f390-having-the-possibility-to-watch-a.md`: D6.
- The picture: `.softfield/cards/f390-mockup/live-box.html`, Proposed, the Now plate.
- `factory_dashboard/templates/_partials/running.html`: the `job N ›` link in each running card.

## Done when
- Each running job on the Now plate shows "Watch live ›" linking to `/jobs/<n>?project=<its project>#live`, in place of "job N ›".
- Nothing else on the plate changes.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
