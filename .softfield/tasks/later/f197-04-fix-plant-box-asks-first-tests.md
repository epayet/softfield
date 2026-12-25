---
id: f197-04-fix-plant-box-asks-first-tests
milestone: f197-reverse-plant-and-plant-and-ask
agent: lead
difficulty: 1
depends_on: []
files:
- tests/factory_dashboard/test_planning.py
tests:
- tests/factory_dashboard/test_planning.py
finding: f89-does-allowance-refresh-at-the-beginning-C1903-1
tests_only: true
---

### Goal
The Plant box's tests check the whole line under the send button for each choice, not only its bold opening.

### Context
Set aside on 2026-12-25: F380 (`b904c1e2`, 2026-12-16) replaced the two buttons and the helper line this ticket was written about. Read "Replan (lead, 2026-12-25)" in `.softfield/cards/f197-reverse-plant-and-plant-and-ask.md`.
- The finding's second half, the `ask` value each button sends, is covered: `test_the_plant_form_posts_a_plant_request` in `tests/factory_dashboard/test_coming.py` presses send for each choice and checks the stored value.
- What is left is wording only: `test_the_send_button_and_its_line_follow_the_choice` in `tests/factory_dashboard/test_planning.py` checks the bold opening of `[data-hint]`. The full lines are in `plantWords` in `factory_dashboard/templates/planning.html`.
- Bring it back only if a wrong line ever reaches the page: a test holding five sentences has to change with every rewording.

### Done when
- `test_the_send_button_and_its_line_follow_the_choice` checks the full text of `[data-hint]` for its five cases, and fails when one of the lines is changed
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass

```yaml
# --- runner ---
result: blocked
reason: the lead ticket changed nothing
```
