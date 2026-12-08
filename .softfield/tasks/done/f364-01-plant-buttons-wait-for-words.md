---
id: f364-01-plant-buttons-wait-for-words
milestone: f364-the-buttons-to-plant-stuff-should
difficulty: 2
files:
  - factory_dashboard/templates/planning.html
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_coming.py
tests:
  - tests/factory_dashboard/test_coming.py
---

### Goal
The Planning room's three Plant buttons are switched off until the Plant box holds a letter, and every `.btn` has one switched-off look.

### Context
Read `.softfield/cards/f364-the-buttons-to-plant-stuff-should.md` (Done when, D1 to D3). The picture to build is `.softfield/cards/f364-mockup/plant-box.html` (Proposed).
- The form is `#plant` in `factory_dashboard/templates/planning.html`: buttons `#plant-ask`, `#plant-build`, `#plant-only`; the box is `textarea[name="text"]`. Render the three buttons `disabled`.
- The page's script already has a `document` `input` listener for the box (it clears `again` when the box is emptied). Extend it to set the three buttons' `disabled` from `!form.elements.text.value.trim()`, and run the same check once at load. Keep it one listener on the document: the form is drawn again after each plant (F13).
- The refused note's Try again button (`again-…`) fills the box in its `onclick`; make it dispatch an `input` event on the box after filling it.
- In `factory_dashboard/static/dashboard.css` (the f81-03 buttons block), replace `.btn.go:disabled` with one `.btn:disabled` rule of the same declarations, add `.btn.build:disabled::before { background: var(--stripe-dim); }`, and remove `.idea .btn.plain:disabled` (now covered). Leave `.btn.first:disabled` as it is.
- Follow the browser tests at the top of `tests/factory_dashboard/test_coming.py` (`test_the_plant_form_posts_a_plant_request`, `open_page`). `page.fill` fires `input`, so the existing tests keep working.

### Done when
- on `/planning` with an empty box, `#plant-ask`, `#plant-build` and `#plant-only` are disabled; filling the box with spaces only leaves them disabled
- filling the box with a word enables all three; clearing it disables them again
- after a plant, the redrawn form's three buttons are disabled
- pressing Try again on a refused note leaves the three buttons enabled
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1600
gate_failures: []
tokens: 2503525
```
