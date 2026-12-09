---
id: f378-01-idea-buttons-keep-their-edges
milestone: f378-simpler-in-factory-dashboard-static-dashboard-2
difficulty: 1
depends_on: []
files:
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_thread.py
tests:
  - tests/factory_dashboard/test_thread.py
---

### Goal
Cut the idea plate's `.idea .btn` rule down to its padding, so its buttons keep the edges every `.btn.plain` and `.btn.build` has.

### Context
Read `.softfield/cards/f378-simpler-in-factory-dashboard-static-dashboard-2.md` (D1, D2). The picture to build is `.softfield/cards/f378-mockup/idea-plate.html`.
- In `factory_dashboard/static/dashboard.css`, the `.idea .btn` rule (the idea plate's block, two lines) becomes `.idea .btn { padding: 0 14px; }`. `.btn` (the f81-03 buttons block) already sets the rest.
- In the same file, rewrite the F364 D3 comment above `.btn:disabled` so it no longer mentions `.idea .btn` or its `border: 0`: the `:is()` list is there to outweigh `.btn.build` and `.btn.plain`. Leave the rule itself as it is.
- In `tests/factory_dashboard/test_thread.py`, `test_an_emptied_box_disables_both_plant_buttons` has a comment naming `.idea .btn` (border: 0); reword it the same way. Follow that test (`_sheet(db_path, "f28")`, `open_page`, `#idea-f28-1`) for the new test.

### Done when
- a new test: on a thread with a review's idea, before any edit, the idea plate's `Plant` button has computed `border-top-style` `solid`, and `Plant and build` has `border-top-color` equal to the computed `--hazard` colour
- `test_an_emptied_box_disables_both_plant_buttons` still passes (all three switched-off buttons dashed)
- `dashboard.css`'s `.idea .btn` rule holds only `padding: 0 14px`, and no comment in `dashboard.css` or `test_thread.py` mentions `.idea .btn`'s `border: 0`
- the listed `tests:` pass, and the new test fails without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 857
gate_failures: []
tokens: 574776
```
