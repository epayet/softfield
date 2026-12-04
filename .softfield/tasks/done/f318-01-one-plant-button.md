---
id: f318-01-one-plant-button
milestone: f318-simpler-the-plant-button-and-its
difficulty: 2
depends_on: [f284-03-logs-in-the-plate]
files:
  - factory_dashboard/templates/_partials/plant_ask.html
  - factory_dashboard/templates/projects.html
  - factory_dashboard/templates/_partials/app_row.html
tests:
  - tests/factory_dashboard/test_projects.py
  - tests/factory_dashboard/test_stacks_routes.py
---

### Goal
The Projects page's "Plant and ask the lead" button and its on-its-way words are written once, in a Jinja macro, and every place that shows them uses it; the page looks and behaves exactly as before.

### Context
Read D1 and D2 in `.softfield/cards/f318-simpler-the-plant-button-and-its.md`. The example to follow for a shared macro file is `factory_dashboard/templates/_partials/allowance_bar.html`, imported by `factory_dashboard/templates/_partials/allowance.html` and `factory_dashboard/templates/planning.html`.
- Today the button (with its `hx-post="/requests"`, `hx-target="next .app-sent"`, `hx-vals` and `hx-on::before-request`) and the `<div class="app-sent way"></div>` after it are written out four times: in `factory_dashboard/templates/projects.html` in Needs you (the broken app's fix) and in both "No stack yet" branches (the stack plant), and in `factory_dashboard/templates/_partials/app_row.html` (the broken app's fix). The words "On its way: the runner plants it and asks the lead at its next pick" also appear twice more, as the static `.way-words` span of a request already sent (`app_row.html` and the stack row in `projects.html`).
- New file `factory_dashboard/templates/_partials/plant_ask.html` holds `plant_ask(project, value, label)`, which renders the button and its `.app-sent` div with the markup, classes and attributes of today, and `plant_way()`, which renders the static `.way-words` span. The words live once, in that file.
- In `projects.html`, the two "No stack yet: the factory can't run it." blocks (the `stack_asked` branch with neither `on_its_way` nor `key`, and the `stack_plant` branch) are the same markup: draw it once, under one condition that keeps today's cases.
- The rendered HTML of each case stays the same apart from whitespace.

### Done when
- `plant_ask.html` holds the button, the sent box and the on-its-way words; `projects.html` and `app_row.html` import it and no longer write the button or the words themselves
- the sentence "On its way: the runner plants it and asks the lead at its next pick" appears in exactly one file under `factory_dashboard/templates/`
- the "No stack yet: the factory can't run it." row is written once in `projects.html`
- the listed `tests:` pass unchanged, and a new test in `tests/factory_dashboard/test_projects.py` checks the Projects page still shows "Plant and ask the lead for a stack" for a project without a stack and its on-its-way words once one is sent
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 2
duration_s: 3837
gate_failures: ['tests-fail-on-main']
tokens: 4776931
```
