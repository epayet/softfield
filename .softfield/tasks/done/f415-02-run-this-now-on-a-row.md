---
id: f415-02-run-this-now-on-a-row
milestone: f415-on-any-row-of-the-queue
difficulty: 4
depends_on:
  - f415-01-run-now-goes-next
files:
  - factory_dashboard/queue.py
  - factory_dashboard/templates/queue.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_queue.py
agent: lead
area: factory
---

## Goal
Every row of the Queue page that can go has a Run this now button inside its opened row, which says what it stops and shows at once that it was asked.

## Context
- The picture to build: `.softfield/cards/f415-mockup/run-now.html` (Proposed).
- Read `.softfield/cards/f415-on-any-row-of-the-queue.md`, D6 and D7.
- The example to follow is Skip, in `factory_dashboard/templates/queue.html` (the `skip_bar` macro, `showSkip` and its two listeners), `factory_dashboard/queue.py` (`skippable`, `skipping`, `open_skips`) and `.skip-bar` / `.skip-btn` in `factory_dashboard/static/dashboard.css`. Reuse its bar and button styles rather than copying them.
- The request is `run_now` (ticket 01): posted to `/requests` with the row's `key` as subject and the row's own project, no value. It stays open until its row starts, so an open one is what the page draws as asked.
- The page swaps `#queue-live` every 30 s and keeps the open folds by their ids.

## Done when
- An opened row that can go, in the fast lane, Jobs, Can go or its fold of more rows, has a Run this now button at least 44 px high; the closed row shows none.
- A lead ticket that "goes when nothing else can" has it. The row at work, a row that waits and Copilot's pre-review don't.
- Beside it, one line says what the press does: "Stops <the job in hand>, keeps its work, and this goes next, once. The board's order stays." With a job in hand that can't be skipped: "Goes next, once, when <the job in hand> ends: it can't be stopped." With nothing at work: "Goes next, once. The board's order stays."
- Pressed, without a reload: the row shows "Runs next…" with the dashed on-its-way edge and the button goes. A press that doesn't arrive gives the button back with "Didn't reach the factory: press again."
- While the request is open, also after a reload: the row stays so, the skippable job on Working now says "Skipping…" and names the row that goes next, with no Skip button, and On its way lists "Run now · <row>".
- A row of one project never shows as asked for a request of another.
- It looks as in the mock-up on a phone (390 px) and on a wide screen, dark and light.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
