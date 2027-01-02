---
id: f432-03-plant-box-opens-in-one-test
milestone: f432-clean-ups-from-reviews-7
area: factory
difficulty: 1
tests_only: true
depends_on: []
files:
  - tests/factory_dashboard/test_coming.py
tests:
  - tests/factory_dashboard/test_coming.py
---

### Goal
One test reads the planning page once and checks the Plant box as it opens, in place of four that each load the page.

### Context
All in `tests/factory_dashboard/test_coming.py`, a long file: go to lines 2170 to 2206. These four tests become one, `test_the_plant_box_opens_with_its_button_its_line_and_the_lane_off`:
- `test_the_send_button_says_what_it_will_do`
- `test_the_send_button_is_go_when_ask_or_build`
- `test_the_hint_explains_the_chosen_way`
- `test_the_lane_switch_is_off_when_the_box_opens`

Leave `test_the_plant_box_opens_on_ask_the_lead_first_and_just_plant_last`, just above them, and the browser tests below them as they are.

**Every assertion of the four is kept in the new test.**

### Done when
- the four tests are gone and the new one loads the page once
- it fails if the send button doesn't say "Plant and ask the lead", or lacks the class `btn` or `go`
- it fails if the line under the button doesn't start with `<b>Ask the lead:</b>`, or names "Build" or "Just plant"
- it fails if the Fast lane switch is missing or its `aria-pressed` isn't "false"
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 606
gate_failures: []
tokens: 320700
```
