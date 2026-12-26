---
id: f422-02-the-logs-box-keeps-its-height
milestone: f422-there-is-some-layout-shifting-going
difficulty: 2
depends_on: []
files:
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_projects.py
---

### Goal
An open Logs box on the Projects page is 12 lines tall from the moment it opens, so its lines arriving push nothing down.

### Context
The picture to build is Proposed in `.softfield/cards/f422-mockup/app-row-steady.html`; the decision is D6 in `.softfield/cards/f422-there-is-some-layout-shifting-going.md`.
- The box is `.tail pre` in `factory_dashboard/static/dashboard.css`: it has a `max-height` of 12 lines and no height.
- Follow `test_the_logs_box_shows_new_lines_after_five_seconds` in `tests/factory_dashboard/test_projects.py`: it opens the box and changes its lines through `docker.logs`. Measure with `bounding_box()`.

### Done when
- in a browser, the open box has the same height with no lines yet, with one line and with 50 lines
- with 50 lines it scrolls inside, as today
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 2
duration_s: 2077
gate_failures: ['tests-fail-on-main']
tokens: 2381554
```
