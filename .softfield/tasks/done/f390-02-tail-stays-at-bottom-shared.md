---
id: f390-02-tail-stays-at-bottom-shared
milestone: f390-having-the-possibility-to-watch-a
difficulty: 2
depends_on: []
files:
  - factory_dashboard/static/projects.js
  - factory_dashboard/templates/base.html
tests:
  - tests/factory_dashboard/test_stacks_routes.py
---

## Goal
The "stay at the bottom unless the owner scrolled up" rule of a `.tail pre` box lives once, in `base.html`'s shared script, so every page's live box gets it (F390 D5).

## Context
- `.softfield/cards/f390-having-the-possibility-to-watch-a.md`: D5.
- `factory_dashboard/static/projects.js`: the `htmx:beforeSwap` and `htmx:afterSwap` handlers on `.tail pre` near the end of the file are the rule. Move them; the open and close of the Logs box (`[data-tail]`, `sync`) stay in projects.js.
- `factory_dashboard/templates/base.html`: its inline script, where `window.liveIdle` is defined, is the shared place.
- `tests/factory_dashboard/test_stacks_routes.py` already drives the Logs box in a browser; follow its tests for the new one.

## Done when
- On `/projects`, an open Logs box still jumps to its newest line after each refresh, and stays where the owner scrolled when they scrolled up, as today.
- A `.tail pre` box on a page that doesn't load projects.js behaves the same (the test can add one to the page).
- projects.js no longer holds `htmx:beforeSwap` or `htmx:afterSwap` handlers.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1017
gate_failures: []
tokens: 2474705
```
