---
id: f384-02-every-live-part-catches-up
milestone: f384-lead-suggestion-background-dashboard-tabs-keep
difficulty: 3
depends_on: []
finding: f384-lead-suggestion-background-dashboard-tabs-keep-F1
files:
  - factory_dashboard/templates/overview.html
  - factory_dashboard/templates/_partials/line.html
  - factory_dashboard/templates/floor.html
  - factory_dashboard/templates/proposal.html
  - factory_dashboard/templates/queue.html
  - factory_dashboard/templates/_partials/app_row.html
  - factory_dashboard/static/projects.js
tests:
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_line.py
  - tests/factory_dashboard/test_proposal.py
  - tests/factory_dashboard/test_queue.py
  - tests/factory_dashboard/test_stacks_routes.py
---

### Goal
Coming back to a hidden tab, the Overview, the line, a proposal, the queue and the Projects page update at once, as `/planning`, a thread and the board already do.

### Context
- Since F384 a hidden page stops every poll that waits on `window.liveIdle()` (`factory_dashboard/templates/base.html`). Coming back, it sends `live-resume` on `document`, but only `#live-poll`, the planning desk (`factory_dashboard/templates/planning.html`, the worked example), a thread and `factory_dashboard/static/board.js` listen. The others wait for their next tick, up to 5 s (30 s on the queue).
- Add `, live-resume[window.liveIdle()] from:document` to the `hx-trigger` of: `#live-needs-you` in `factory_dashboard/templates/overview.html` (it also brings the Overview's top bar), `#line-live` in `factory_dashboard/templates/_partials/line.html` and `factory_dashboard/templates/floor.html`, the waiting poll in `factory_dashboard/templates/proposal.html`, `#queue-live` in `factory_dashboard/templates/queue.html`, and the busy row's poll in `factory_dashboard/templates/_partials/app_row.html`.
- `factory_dashboard/static/projects.js`: its `follow` also runs on `live-resume`, as the board's does (`factory_dashboard/static/board.js`, near the end).
- Existing tests pin these trigger strings (`test_overview.py`, `test_line.py`, `test_proposal.py`, `test_queue.py`, `test_stacks_routes.py`): change only those assertions, and say which in the commit.
- The browser test to follow is `test_a_page_coming_back_polls_at_once_and_its_top_bar_is_current` in `tests/factory_dashboard/test_app.py` (`SET_HIDDEN`, `page.clock`).

### Done when
- a hidden Overview made visible again asks `/live` at once, and its top bar and Needs you show the new state before the next 5 s tick
- the line, a proposal waiting, the queue, a busy app row and the Projects page each ask at once on `live-resume`, and not while `liveIdle()` is false
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 815
gate_failures: []
tokens: 674776
```
