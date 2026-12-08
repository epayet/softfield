---
id: f360-01-start-answers-in-place
milestone: f360-i-created-a-new-project-and
difficulty: 3
depends_on: []
files:
  - factory_dashboard/templates/projects.html
  - factory_dashboard/static/projects.js
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_projects.py
---

### Goal
On the Projects page, "Start it" answers where it was pressed: a slip under the button says the project is on its way, and once the runner has taken the request the list redraws by itself, the slip says "Started" with a link to the first card, and the form is empty and enabled again. No reload.

### Context
The picture to build: `.softfield/cards/f360-mockup/start-answer.html` (Proposed). Read "What happened" and D1–D3 in `.softfield/cards/f360-i-created-a-new-project-and.md`.
- `factory_dashboard/templates/projects.html`: the `#start-form`, its `#start-sent` target, the `asked_plate` macro and its `stations`, and the `#start-plate` template.
- `factory_dashboard/static/projects.js`: the first block (the start script, whose `htmx:beforeRequest` draws the dashed plate and disables the form) and the second (its `archive-sent-` branch redraws `#projects-order` on a done line; follow it, including the "order bar hidden" check).
- `factory_dashboard/templates/_partials/request.html`: the line `/requests` swaps into `#start-sent`, then `p.request.done` with the runner's result. Leave it unchanged.
- `factory_dashboard/static/dashboard.css`: the "Start a project" rules (`.proj-asked`, `.way-plate`, `.stations`, `.intake`) and the tokens at the top. The slip's striped left edge is `var(--stripe)`, as `.archived .confirm::before`; its "on its way" outline is the `.way-plate` dashed `--opus`; a refused slip's edge is `--fail`.
- The new project is the `li.proj` whose `data-key` was not in `#projects-order` before the press (record the keys in `htmx:beforeRequest`). Its plate holds the "Answer on its first card →" link to copy.
- Remove `.projects-page .on-its-way` from `dashboard.css` if nothing else uses the class on the Projects page any more (grep templates and scripts).

### Done when
- the page has a `<template id="start-slip">` and `#start-sent` sits inside the drawn slip; on the press the slip shows dashed, tagged "Sent · <name>", stations at step 1, and a link to the dashed plate
- on the done line, `#projects-order` is redrawn (not while moves are held unsent), the slip reads "Started · <name>" with stations at step 2 and the new plate's "Answer on its first card →" link, and the form is reset and enabled
- when no new `li.proj` appears, the slip reads "Not started" with the runner's words and a `--fail` edge, and the form is enabled with its words kept
- a test renders `/projects` and asserts the `start-slip` template and its parts are there; the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1519
gate_failures: []
tokens: 2660878
```
