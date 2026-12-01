---
id: f294-04-board-without-directions
milestone: f294-this-was-a-suggestion-card-is
agent: developer
difficulty: 1
depends_on:
  - f294-01-sonnet-for-hard-developer-tickets
files:
  - factory_dashboard/board.py
  - factory_dashboard/line.py
tests:
  - tests/factory_dashboard/test_board.py
  - tests/factory_dashboard/test_line.py
---

### Goal
The board and the line say what a ticket that failed twice waits for now: Sonnet's last try, not a direction.

### Context
Read D5 in `.softfield/cards/f294-this-was-a-suggestion-card-is.md`. Then read `open_directions` and `waits_direction` in `factory_dashboard/board.py`, which query `work_queue` rows of kind `direction`. f294-01 renamed that kind to `last-attempt`. Also find the `"checks→lead"` label in `factory_dashboard/line.py`, and the tests reading them (search `waits_direction` and `failed twice` under `tests/factory_dashboard/`).

### Done when
- the board's query reads `work_queue` rows of kind `last-attempt`, and a ticket with one open shows "waits for Sonnet's last try"
- the line's `"checks→lead"` label reads exactly "failed twice: Sonnet's last try · 3×: escalation"
- tests assert both texts, and no other label changes
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 679
gate_failures: []
tokens: 1010904
```
