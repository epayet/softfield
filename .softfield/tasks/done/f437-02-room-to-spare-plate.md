---
id: f437-02-room-to-spare-plate
milestone: f437-i-think-we-already-have-logic
difficulty: 3
depends_on: [f437-01-claude-takes-developer-tickets-with-room]
files:
  - factory_dashboard/overview.py
  - factory_dashboard/planning.py
  - factory_dashboard/templates/_partials/allowance.html
  - factory_dashboard/templates/_partials/allowance_bar.html
  - factory_dashboard/templates/planning.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_planning.py
---

### Goal
Claude's week meter shows a "Room to spare" plate while Claude takes developer tickets, on the Overview and on the Planning page.

### Context
The picture to build is `.softfield/cards/f437-mockup/room-to-spare.html`. Read D5 in `.softfield/cards/f437-i-think-we-already-have-logic.md`, then `claude_pace` and `_live_context` in `factory_dashboard/overview.py`, and the `pace_plate` macro in `factory_dashboard/templates/_partials/allowance_bar.html`, which both pages use.
- Add `claude_room(conn, project, now)` to `factory_dashboard/overview.py`, beside `claude_pace`. It builds the windows as the runner does (`waits._claude_windows_from`, then `waits._pick_windows` with no queued rows) and returns what the runner's own `claude_room` in `runner/waits.py` answers. Don't write the 15 points or the rule again.
- It is a value of its own, not a field of `WeekPace`: `claude_pace` is None while the week's lever is on, and the plate must still show then.
- The plate reuses `.stop-plate`, with a class `room` that makes its edge and title `var(--good)`.

### Done when
- with the week at 11% and its pace line at 47%, both pages show the plate: "Room to spare", "Claude takes developer tickets too", "36 points under today's pace"
- the same with the week's "keep board order" lever on
- with less than 15 points of room, or the 5-hour window past its mark with its lever off, there is no "Room to spare" plate
- in the week's last 10% with room and the lever off, the "Last hours" plate adds "Claude takes developer tickets too", and no second plate shows
- the "Over pace" plates and Copilot's meter are unchanged
- the Overview's "How to read the allowance" has a line for the plate, worded as in the mock-up
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 6183
gate_failures: ['task-tests', 'stopped']
tokens: 8533417
```
