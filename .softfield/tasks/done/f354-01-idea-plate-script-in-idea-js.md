---
id: f354-01-idea-plate-script-in-idea-js
milestone: f354-simpler-factory-dashboard-templates-partials-idea-3
difficulty: 2
depends_on: []
files:
  - factory_dashboard/static/idea.js
  - factory_dashboard/templates/_partials/idea.html
  - factory_dashboard/templates/base.html
tests:
  - tests/factory_dashboard/test_thread.py
area: factory
---

## Goal
The idea plate's inline scripts live in one static file, `factory_dashboard/static/idea.js`, as named functions; the template calls them in one short call per attribute, and the plate behaves exactly as today.

## Context
- Read `.softfield/cards/f354-simpler-factory-dashboard-templates-partials-idea-3.md`, D1–D4.
- The plate: `factory_dashboard/templates/_partials/idea.html`. Its five inline handlers: the textarea's `oninput`, Put them back's `onclick` (`[data-undo]`), each Plant button's `hx-on::config-request` and `hx-on::before-request` (`[data-press]`), and Edit first's `onclick` (`[data-edit]`).
- Create `factory_dashboard/static/idea.js` with one plain top-level function per handler (names in D2), each taking the element (`this`) and, for config-request, the htmx `event`. Move today's code into them unchanged in behaviour, one statement per line.
- Load it in `factory_dashboard/templates/base.html` with `<script src="{{ static('idea.js') }}" defer></script>`, next to the lines loading `factory_dashboard/static/charts.js` and `factory_dashboard/static/notify.js`.
- In the template, each handler becomes one call, e.g. `onclick="ideaEdit(this)"`, `hx-on::config-request="ideaSendWords(this, event)"`.
- This changes no behaviour: change no test, and add none.

## Done when
- `factory_dashboard/static/idea.js` holds five named functions, one per handler listed above
- `factory_dashboard/templates/_partials/idea.html` contains no `querySelector`, `JSON.parse` or `const`: each handler attribute is a single function call
- `factory_dashboard/templates/base.html` loads `idea.js` with `defer`
- a plantable plate, with and without the owner's earlier words, still opens Edit first with the right text, greys the Plant buttons on an empty box, puts the lead's words back, sends the box's words and turns "on its way" at the press
- `tests/factory_dashboard/test_thread.py` passes unchanged
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 518
gate_failures: []
tokens: 527167
```
