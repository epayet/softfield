---
id: f265-09-logs-box-scroll-holds-nothing
milestone: f265-the-factory-now-section-in-planning
difficulty: 3
depends_on: [f265-08-logs-box-keeps-up]
files:
  - factory_dashboard/templates/base.html
  - factory_dashboard/templates/_partials/app_row.html
tests:
  - tests/factory_dashboard/test_projects.py
finding: f265-checkpoint-2
---

## Goal
A scroll inside an app's Logs box, its own to the bottom or the owner's, holds no live part of the page, and only text selected inside the box holds its lines.

## Context
- Read D9 in `.softfield/cards/f265-the-factory-now-section-in-planning.md`.
- `factory_dashboard/templates/base.html` has two `scroll` listeners. The first sets `lastScroll`, which `window.liveIdle` reads; it listens with `capture: true`, so it gets the box's scrolls. The second moves the phone's top bar; element scrolls don't bubble, so it never got them. f265-08 put its `.tail pre` guard in the second, where it does nothing: a scroll of the box still makes `liveIdle()` false for 2 s.
- f265-08's trigger in `factory_dashboard/templates/_partials/app_row.html` holds the box for a selection anywhere on the page.
- `test_live_idle_stays_true_after_the_box_scroll` in `tests/factory_dashboard/test_projects.py` passes without any fix: its two lines don't make the box scroll, and it asks before the new lines have arrived. It needs enough lines to overflow the box, and to wait for the new line to show before asking.
- `test_a_running_row_carries_no_trigger` pins the trigger string: change that assertion if the string changes, and say so in the commit.

## Done when
- in the browser, with a box that overflows: once a tick's new lines show, the box is at the bottom and `window.liveIdle()` is still true
- the owner scrolling up inside the box leaves `window.liveIdle()` true
- the dead `.tail pre` line in the top bar's listener is gone; a scroll of the page itself still makes `liveIdle()` false for 2 s
- with text selected elsewhere on the page, a 5 s tick still brings the box's new lines; selected inside the box, it leaves them as they were
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 3131
gate_failures: []
tokens: 3483211
```
