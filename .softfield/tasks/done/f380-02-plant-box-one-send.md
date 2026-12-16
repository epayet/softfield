---
id: f380-02-plant-box-one-send
milestone: f380-i-want-to-be-able-to-6
agent: developer
difficulty: 5
depends_on: [f380-01-lane-plant-goes-first]
area: factory
files:
  - factory_dashboard/templates/planning.html
  - factory_dashboard/static/dashboard.css
  - factory_dashboard/coming.py
tests:
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_coming.py
---

### Goal
The Plant box asks "Then": Ask the lead, Build or Just plant, with a Fast lane switch under Build, and sends with one button that says what it will do.

### Context
- The picture to build: `.softfield/cards/f380-mockup/plant-box.html` (Proposed, A). Read D5 and D6 in `.softfield/cards/f380-i-want-to-be-able-to-6.md`.
- The form is `#plant` in `factory_dashboard/templates/planning.html`; its `hx-vals` builds the `plant` value. The value keeps today's keys: `ask` for Ask and Build, `build: true` for Build, plus `lane: true` with the switch on (Ask or Build only).
- The lane button look is `.btn.first` in `factory_dashboard/static/dashboard.css`; the lane stripe is written out there in `.fast-lane::before` and `.btn.first i`: make it the token `--lane-stripe` (light theme too) and use it in both.
- Coming's rows come from `coming` in `factory_dashboard/coming.py`.
- Follow the browser tests already in `tests/factory_dashboard/test_planning.py` for a phone and a wide screen.

### Done when
- the box shows the Then selector with Ask the lead chosen, a Fast lane switch that is off, and one send button
- the chosen segment's underline is a yellow bar for Ask the lead, the hazard stripe for Build and a thin `--ink-2` bar for Just plant
- the lane switch can be turned on under Ask the lead and Build; under Just plant it is off and dashed
- the button reads "Plant and ask the lead", "Plant and ask the lead · fast lane", "Plant and build", "Plant and build · fast lane" or "Plant" for the choice, and the line under it explains that way only; Plant's button is outlined, not yellow
- each choice sends the value today's matching button sends; with the lane on it adds `lane: true`
- after a send the box is drawn with Ask chosen and the lane off
- a waiting plant in Coming shows "build", "build · fast lane" or "ask · fast lane"; plain Ask and Plant show nothing
- on a 390 px wide page the box fits without sideways scrolling, the segments and switch at least 44 px tall
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 6332
gate_failures: ['task-tests', 'stopped']
tokens: 11488438
```
