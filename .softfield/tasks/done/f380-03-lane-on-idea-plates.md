---
id: f380-03-lane-on-idea-plates
milestone: f380-i-want-to-be-able-to-6
agent: developer
difficulty: 3
area: factory
files:
  - factory_dashboard/templates/_partials/idea.html
  - factory_dashboard/static/idea.js
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_thread.py
---

### Goal
A review's idea plate gets the Plant box's Fast lane switch, so an idea can be planted to build (or to ask the lead) in the fast lane in two taps.

### Context
- The picture to build: `.softfield/cards/f380-mockup/idea-plate.html` (Proposed A). Read D8 in `.softfield/cards/f380-i-want-to-be-able-to-6.md`.
- The plate is `factory_dashboard/templates/_partials/idea.html`; the review, the milestone page's sheet and the weekly report all draw it, so one change reaches all three.
- The switch's look and markup are the Plant box's: `.opt` with `data-opt="lane"` in `factory_dashboard/templates/planning.html` and `.opt` in `factory_dashboard/static/dashboard.css`. Reuse those rules; don't copy them.
- The plant value is built server-side by `idea_vals` in `factory_dashboard/milestones.py` and left as it is. `ideaSendWords` in `factory_dashboard/static/idea.js` already rewrites the value at `htmx:configRequest`: with the plate's switch on, it also sets `lane: true` (only on a value with `ask: true`, which Plant and ask the lead and Plant and build carry). The runner already reads `lane` on any plant (`planner.lanes`, ADR 62): nothing changes in `runner/`.
- The lane button look is `.btn.first` with its striped `<i>`.

### Done when
- every plantable plate shows a Fast lane switch, off as the plate is drawn; a planted, refused-and-planted or on-its-way plate shows none
- with the switch on, "Plant and ask the lead" reads "Ask · fast lane" and "Plant and build" reads "Build · fast lane", both drawn as `.btn.first` with the lane stripe; Plant is disabled; Edit first is unchanged
- with the switch off, the plate looks and sends exactly as today
- pressing Build · fast lane sends the value Plant and build sends plus `lane: true`; Ask · fast lane sends Plant and ask the lead's plus `lane: true`; with Edit first open, the box's words are sent as today
- the plate's "On its way" line reads "On its way · fast lane · planted at the runner's next pick" after a lane press
- on a 390 px wide page the plate fits without sideways scrolling, the switch at least 44 px tall
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2870
gate_failures: []
tokens: 6796462
```
