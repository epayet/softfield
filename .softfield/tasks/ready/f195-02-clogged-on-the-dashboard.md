---
id: f195-02-clogged-on-the-dashboard
milestone: f195-i-ve-reduced-the-context-window
difficulty: 5
depends_on: [f195-01-local-model-speed]
agent: lead
files:
  - factory_dashboard/app.py
  - factory_dashboard/line.py
  - factory_dashboard/static/factory.js
  - factory_dashboard/static/dashboard.css
  - factory_dashboard/templates/base.html
  - factory_dashboard/templates/_partials/live.html
  - factory_dashboard/templates/_partials/bar_local.html
tests:
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_line.py
---

### Goal
A strip under the top bar and the floor say the local model is clogged, and why, as `.softfield/cards/f195-mockup/clogged.html` draws it.

### Context
The mock-up is the picture to build. Read D3, D4 and D6 in `.softfield/cards/f195-i-ve-reduced-the-context-window.md`, then `top_bar` in `factory_dashboard/app.py`, `factory_dashboard/templates/_partials/bar_status.html` and `factory_dashboard/templates/_partials/live.html` (how a part of the bar refreshes), `_wait` in `factory_dashboard/line.py`, and `clog` and `machine` in `factory_dashboard/static/factory.js`.

### Done when
- while the latest `local_readings` row is clogged and a run is live, every page shows the strip with "Local model slow: N tokens a second, normally M. Its tickets wait", "Local model won't load: the GPU is out of memory. Its tickets wait" or "Local model isn't answering: LM Studio says "<its error>". Its tickets wait"
- the strip is a 44 px tap target and reads whole at phone width
- tapping the strip or Qwen's machine opens the panel: the reading, since when, the waiting tickets, GPU memory by what uses it, and the two steps; the panel stays open across the page's 5-second refresh
- the bar's status still says what runs, and the floor's `local_clog` draws the clog sign on the local machine while the lead's machine works
- when it recovers, the strip and the sign go by themselves; a stopped factory shows neither
- any new colour joins the tokens in both themes
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
