---
id: f355-02-working-now-plate
milestone: f355-the-queue-page-put-jobs-go
difficulty: 3
depends_on: []
files:
  - factory_dashboard/queue.py
  - factory_dashboard/templates/queue.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_queue.py
area: factory
---

## Goal
While something is being worked on, the queue page shows it first, right under its title, with a link down to its row.

## Context
- The picture to build: `.softfield/cards/f355-mockup/working-now-on-top.html` (Proposed, the "Working now" plate).
- Read `.softfield/cards/f355-the-queue-page-put-jobs-go.md`, D2 and D3.
- The rows at work: `Row.at_work`, `_at_work` and `Queue` in `factory_dashboard/queue.py` (F343). Add `Queue.working`, the rows whose `at_work` is set, in plan order.
- The page: `factory_dashboard/templates/queue.html`, its `row` macro (reuse its look; the plate's copy must not repeat the row's `id`s) and its fold-keeping script, which a new small named function joins for D3.
- The look: the `.at-work` and `.now-tag` rules and the `.queue-page` rules in `factory_dashboard/static/dashboard.css`; the plate's frame follows the `.panel` corner ticks and plate head there.
- The tests to follow: the at-work tests in `tests/factory_dashboard/test_queue.py`.

## Done when
- With a live job on a row, a `#q-now` plate titled "Working now" is the first thing under the page's title, above "What drives the order now", showing that row lit as below and a link "Row N in the queue ↓" to `#row-N`.
- Two live jobs give two entries, in plan order; with no live job, or none matching a row, there is no plate.
- The link opens the fold the row is in ("more that can go" or a Waits fold) before scrolling to it.
- The lit row below keeps its place, its number and its tag; the page still refreshes every 30 s with the folds as the owner left them.
- It looks as in the mock-up at 390 px and on a wide screen.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 209
gate_failures: ['ruff', 'task-tests']
tokens: 3037
```
