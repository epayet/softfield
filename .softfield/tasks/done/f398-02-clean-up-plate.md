---
id: f398-02-clean-up-plate
milestone: f398-let-one-card-gather-several-small
agent: developer
area: factory
difficulty: 3
depends_on: [f398-01-simpler-plants-gather]
files:
  - factory_dashboard/templates/_partials/idea.html
  - factory_dashboard/sheet.py
  - tests/factory_dashboard/test_sheet.py
tests:
  - tests/factory_dashboard/test_sheet.py
---

### Goal
On a review page, a `Simpler:` idea's plate offers one "Add to clean-ups" button and "Edit first", and once added it reads "<key> Gathered · open its thread".

### Context
- The picture to build: `.softfield/cards/f398-mockup/clean-up-plate.html` (Proposed side).
- `.softfield/cards/f398-let-one-card-gather-several-small.md`: Decision D6.
- `factory_dashboard/templates/_partials/idea.html`: the loop over the three Plant buttons, and the `planted` link at the end. Keep the `data-press`, `hx-*` attributes and "Edit first" as the other buttons have them, so Edit first's words still go with the press.
- `factory_dashboard/sheet.py`: `idea_vals` builds each button's `hx-vals`; `idea_plate` and the places that render the plate template pass `vals_plant`, `vals_ask`, `vals_build`. Tell the template that an idea is a `Simpler:` line with `planner.is_simpler` from `runner/planner.py` (added by f398-01), never a second copy of the test.
- Tests: follow the plate tests in `tests/factory_dashboard/test_sheet.py` that look for "Plant and build" in a review's ideas.

### Done when
- a review page's `Simpler:` idea shows "Add to clean-ups" and "Edit first" and none of the three Plant buttons, with the hint "The card goes to the lead to plan and build when it holds 3 lines."
- "Add to clean-ups" sends a `plant` request with the idea's text, area and `from`
- a planted `Simpler:` idea reads "<key> Gathered · open its thread", linking to the card's thread
- every other idea's plate is unchanged
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 5122
gate_failures: ['task-tests', 'stopped']
tokens: 7089062
```
