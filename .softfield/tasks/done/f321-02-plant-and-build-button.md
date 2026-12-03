---
id: f321-02-plant-and-build-button
milestone: f321-i-want-to-be-able-to-5
difficulty: 4
depends_on:
  - f321-01-build-plants-approve-themselves
files:
  - factory_dashboard/templates/planning.html
  - factory_dashboard/templates/_partials/idea.html
  - factory_dashboard/templates/thread.html
  - factory_dashboard/milestones.py
  - factory_dashboard/planning.py
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_milestones.py
  - tests/factory_dashboard/test_thread.py
area: factory
---

## Goal
The owner can press "Plant and build" on the Plant box and on every review's idea, and the card's thread says whether its plan was approved on its own or held for them.

## Context
- The picture to build: `.softfield/cards/f321-mockup/plant-and-build.html` (Proposed).
- Read `.softfield/cards/f321-i-want-to-be-able-to-5.md`, D1 and D5, and `.softfield/adr/57-plant-and-build.md`.
- The Plant box: `factory_dashboard/templates/planning.html` (`#plant`, its hidden `ask` field and `#plant-ask`, `#plant-only`); its value is built in the form's `hx-vals`.
- The idea plate: `factory_dashboard/templates/_partials/idea.html` (the loop over the Plant buttons) and `idea_vals`, `idea_plate` in `factory_dashboard/milestones.py`.
- The thread's card head: `#steps-note` in `factory_dashboard/templates/thread.html`; the thread's messages and items reach it from `factory_dashboard/planning.py`.
- The runner writes the line "Approved on its own: you planted it to build" on the thread, and an owner item ending "· held for you: <reason>" (f321-01).
- New colours or shapes join the tokens at the top of `dashboard.css` first; the stripe is the existing hazard stripe.

## Done when
- The Plant box shows "Plant and ask the lead" (yellow), "Plant and build", "Plant", in that order, and the status line from the mock-up; "Plant and build" posts a `plant` whose value has `"build": true` and shows on its way at once.
- Each plantable idea plate shows "Plant and build" between "Plant and ask the lead" and "Plant"; it posts the idea's value with `"build": true`, and with Edit first open it sends the box's words.
- A thread whose last runner line is "Approved on its own…" shows the "Planted to build" plate with its time, in place of "Nothing becomes a ticket until you approve it"; a thread with an open item ending "held for you: …" shows the "held for you" plate with that reason.
- Both look as in the mock-up on a phone (390 px) and on a wide screen.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 9893
gate_failures: ['task-tests', 'task-tests']
tokens: 17518710
```
