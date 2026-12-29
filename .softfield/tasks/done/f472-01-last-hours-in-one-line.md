---
id: f472-01-last-hours-in-one-line
milestone: f472-last-hours-lead-tickets-may-use
area: factory
difficulty: 1
depends_on: []
files:
  - factory_dashboard/templates/_partials/allowance_bar.html
  - tests/factory_dashboard/test_meters.py
tests:
  - tests/factory_dashboard/test_meters.py
---

### Goal
The "Last hours" plate under Claude's week says "Claude may use its whole reserve, until …", and no longer says that what's left at the reset is lost.

### Context
Read D1 and D2 in `.softfield/cards/f472-last-hours-lead-tickets-may-use.md`. The code is the `wp.state == "last"` branch of `macro pace_plate` in `factory_dashboard/templates/_partials/allowance_bar.html`; the Overview and `/planning` both call it.
- The small line stays only when there is `room`, with "Claude takes developer tickets too" alone. Without `room` there is no `<small>` at all.
- The tests that pin the old words are in `tests/factory_dashboard/test_meters.py`: search for "lead tickets may use the whole reserve" and "what's left at the reset is lost". `test_last_hours_plate_gains_claude_takes_when_room` and `test_last_hours_on_planning_gains_claude_takes_when_room` cover the plate with room.

### Done when
- on both pages, in the week's last 10%, the plate reads "Last hours", then "Claude may use its whole reserve, until" and the reset
- with room to spare, its small line is "Claude takes developer tickets too" and nothing else; without room, the plate has no small line
- "what's left at the reset is lost" and "lead tickets may use the whole reserve" are on neither page, and the tests check it
- with the week all used, the plate still says "everything waits for the reset" and when
- the "Over pace" and "Room to spare" plates don't change
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 551
gate_failures: []
tokens: 295837
```
