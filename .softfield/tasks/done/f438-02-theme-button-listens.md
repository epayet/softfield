---
id: f438-02-theme-button-listens
milestone: f438-clean-ups-from-reviews-8
area: factory
difficulty: 1
refactor: true
depends_on: []
files:
  - factory_dashboard/templates/base.html
tests:
  - tests/factory_dashboard/test_base.py
---

### Goal
The theme switch's state and title are set by one function, `update()`, which listens to the `themechange` event.

### Context
D2 in `.softfield/cards/f438-clean-ups-from-reviews-8.md`. All the code is in `factory_dashboard/templates/base.html`, in two scripts:
- The first script in the head: its listener on the system's theme sets `data-theme`, then sets `#theme-btn` itself (the `var btn` line and the `if (btn)` block), then dispatches `themechange`. Remove only the part about the button.
- The block under the comment "Theme switch button (f69-01)": add `document.addEventListener("themechange", update);` and remove the `update()` call at the end of the click handler, since the click dispatches `themechange` too.
- **Keep the last `update()` call, which runs once when the page has loaded:** without it the switch is wrong until the first change.

The tests are already in `tests/factory_dashboard/test_base.py`; two of them are `test_live_system_theme_changes_sync_button_and_dispatch_themechange` and `test_the_choice_stays_on_reload`. No new test is needed.

### Done when
- `aria-checked` and the two titles ("Switch to the light theme", "Switch to the night theme") are set by script in one place in `factory_dashboard/templates/base.html`
- pressing the switch, a change of the system's theme and a page load each leave the switch showing the page's theme, as before
- a choice already stored still wins over a change of the system's theme
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 418
gate_failures: []
tokens: 167405
```
