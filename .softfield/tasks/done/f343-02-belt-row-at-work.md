---
id: f343-02-belt-row-at-work
milestone: f343-the-queue-could-show-what-s
difficulty: 2
depends_on:
  - f343-01-row-at-work-on-the-queue
files:
  - factory_dashboard/overview.py
  - factory_dashboard/templates/_partials/queue.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_overview.py
area: factory
---

## Goal
The Overview's Next in line lights the row being worked on right now, as the queue page does.

## Context
- The picture to build: `.softfield/cards/f343-mockup/working-now-row.html` (Proposed, "The Overview's Queue panel").
- Read `.softfield/cards/f343-the-queue-could-show-what-s.md`, D2 and D3.
- f343-01 gave `Row.at_work` and `queue.live_jobs`, and the `.now-tag` and `.at-work` rules in `factory_dashboard/static/dashboard.css`; follow how `factory_dashboard/templates/queue.html` draws them.
- The panel: `_queue_plan` in `factory_dashboard/overview.py` builds the plan with `build`; pass it the live jobs from `queue.live_jobs`. `build(plan, live, max_attempts)` only says "attempt 1 of 3" when given each project's `max_attempts`; the `queue` route in `factory_dashboard/queue.py` gets them from `line._config`, do the same. The macro `row` in `factory_dashboard/templates/queue.html` uses the `classes`, `who_css` and `now_words` properties of `Row` (not its plain `css`) for a row at work. The rows: the `plan.belt` loop in `factory_dashboard/templates/_partials/queue.html`.

## Done when
- With a job running, its row on Next in line has the same tag, edge and wash as on the queue page, in the same colour; a ticket row and a job row alike.
- With nothing running, Next in line is as today.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1229
gate_failures: []
tokens: 2522166
```
