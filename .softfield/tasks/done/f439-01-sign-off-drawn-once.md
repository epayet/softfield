---
id: f439-01-sign-off-drawn-once
milestone: f439-clean-ups-from-reviews-9
area: factory
difficulty: 2
refactor: true
depends_on: []
files:
  - factory_dashboard/templates/_partials/sign_off.html
  - factory_dashboard/templates/thread.html
  - factory_dashboard/templates/milestone.html
tests:
  - tests/factory_dashboard/test_sheet.py
  - tests/factory_dashboard/test_card.py
---

### Goal
The Sign off button, its "Signing off" shape and its status are written in one partial, which the thread page and the milestone page both include.

### Context
D1 in `.softfield/cards/f439-clean-ups-from-reviews-9.md`.
- Both copies are in the section with `id="review"`: in `factory_dashboard/templates/thread.html` from `{% if review.signing_off %}` to the end of the `row-of` with the button, and in `factory_dashboard/templates/milestone.html` the whole inside of the section.
- The new `factory_dashboard/templates/_partials/sign_off.html` holds the `signing_off` / `ripe` choice and everything in it. It reads `review` and `project` from the page.
- Only the classes differ. Each page gives them in a `with` block around its include:
  - thread: `button_class` "btn go", `shape_class` "pill asked", `status_class` "aside"
  - milestone: `button_class` "press", `shape_class` "pill signing", `status_class` "say"
- Worked example of an include in a `with` block: `factory_dashboard/templates/projects.html` with `factory_dashboard/templates/_partials/archive_way.html`.
- On the thread page the `row-of` div goes around the include, and is drawn only when the card is ripe or signing off.
- "Drop this round" in `factory_dashboard/templates/thread.html` looks alike but is another request: leave it.
- **Keep every id, `hx-` attribute and word as it is:** the tests and the press rely on them.

### Done when
- `signoff-button`, `signing-off-shape` and `signoff-status` are each drawn in one file, `factory_dashboard/templates/_partials/sign_off.html`
- both pages show, as before: the button with its status on a ripe card, the runner's words after a refusal, the dashed "Signing off at the runner's next pick" at once after a press and after a reload, and none of them on a card that isn't ripe
- each page's button, shape and status keep the classes they have today; no CSS changes
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1729
gate_failures: []
tokens: 2544985
```
