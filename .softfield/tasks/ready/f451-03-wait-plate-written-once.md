---
id: f451-03-wait-plate-written-once
milestone: f451-clean-ups-from-reviews-12
area: factory
difficulty: 1
refactor: true
depends_on: []
files:
  - factory_dashboard/templates/_partials/allowance_bar.html
  - tests/factory_dashboard/test_overview.py
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_planning.py
---

### Goal
The "lead tickets wait until about" plate is written once in the template, and still shows whenever Claude's week is at its limit.

### Context
D3 in `.softfield/cards/f451-clean-ups-from-reviews-12.md`. The code is `macro pace_plate` in `factory_dashboard/templates/_partials/allowance_bar.html`.
- The plate is there twice, word for word: for state "over" with `wp.limit`, and for state "on" with `wp.limit`. Make the first one's condition `wp and wp.limit`, and delete the second.
- **Don't only delete the second:** with a week's reserve of 0, a full week is "on" its pace shortly before its last 10%, and the plate must still show. `limit` is never set in the last hours, so that plate is safe.
- For the new test in `tests/factory_dashboard/test_overview.py`: `def _room_client` shows how to add readings after `def allowance_client_with`, whose `roles` text is added to the end of project.toml. `"\n[claude]\nreserve = 0.0\n"` sets the week's reserve.

### Done when
- "lead tickets wait until about" is written once in the template
- a new test: with the week's reserve at 0, the week 100% used and its reset in 20 hours, the week's meter shows the "Over pace" plate with "lead tickets wait until about" and the reset; it passes on main's code too
- the "developers first", "Last hours" and "Room to spare" plates show when they did, with the same words
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
