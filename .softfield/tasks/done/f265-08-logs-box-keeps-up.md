---
id: f265-08-logs-box-keeps-up
milestone: f265-the-factory-now-section-in-planning
difficulty: 2
depends_on: [f265-02-live-parts-catch-up]
files:
  - factory_dashboard/templates/_partials/app_row.html
  - factory_dashboard/templates/base.html
tests:
  - tests/factory_dashboard/test_projects.py
---

### Goal
An app's Logs box on the Projects page ("Logs · live every 5 s") brings its new lines every 5 s while it is open, as All lines does, so the owner never has to reload or go to All lines to see them.

### Context
Read the F379 note under Notes and D9 in `.softfield/cards/f265-the-factory-now-section-in-planning.md`.
- The box: `.tail pre` in `factory_dashboard/templates/_partials/app_row.html`. It polls on `every 5s [!this.closest('.tail').hidden && window.liveIdle()]`. After each swap, `factory_dashboard/static/projects.js` scrolls it to the bottom (`pre.scrollTop = pre.scrollHeight`), and the scroll listener in `factory_dashboard/templates/base.html` counts that as the owner scrolling, so the box holds itself and every other live part.
- All lines (`factory_dashboard/templates/app_logs.html`) polls on `every 5s [!window.logsPaused]` and keeps up: the example to follow.
- Two changes:
  1. the box's trigger asks only that the box is open and that no text inside it is selected: a swap of its lines touches nothing the owner types, so `liveIdle()` doesn't apply. The `tail-open` trigger stays;
  2. the scroll listener in `base.html` ignores scrolls inside a `.tail pre`, so the box's own scroll to the bottom, or the owner scrolling inside it, holds no other live part.
- `test_a_running_row_carries_no_trigger` pins today's trigger string: change that assertion to the new one, and say so in the commit. Follow `test_logs_open_and_close_in_the_plate_and_stay_open_through_the_rows_refresh` (its `page.clock`, `open_page` and `poll`) for the browser test.

### Done when
- in the browser, with the page clock installed: Logs opened, new lines given to the fake docker (`docker.logs`), then the clock run 5 s: the box shows the new lines, without a reload, with no wait for the scroll that opening it caused
- after the box's own scroll to the bottom, `window.liveIdle()` is still true
- with text selected inside the box, a 5 s tick leaves its lines as they were
- a closed box asks for nothing (its trigger still reads `hidden`)
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1967
gate_failures: []
tokens: 2209796
```
