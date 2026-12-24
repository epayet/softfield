---
id: f324-02-one-desk-one-poll
milestone: f324-the-planning-page-for-softfield-is
agent: developer
difficulty: 3
depends_on: []
files:
  - factory_dashboard/planning.py
  - factory_dashboard/board.py
  - factory_dashboard/templates/planning.html
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_board.py
tests:
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_board.py
---

### Goal
The Planning and Board pages build their desk once per request, the Board builds its board once, and an open Planning page asks the dashboard for one page every 5 seconds instead of two. Nothing on the pages changes.

### Context
Read `.softfield/cards/f324-the-planning-page-for-softfield-is.md` (D2, D3, D6).
- `factory_dashboard/board.py`, `board_page`: build the floor from the board the page already built (`live_line(conn, project, now, cards=…)` in `factory_dashboard/line.py`), the desk from that floor (`desk(..., line=…)`), and pass `planning_count` to `render`. The floor needs the whole board: when `q` or `kind` narrows the page's board, build the whole one once for this (`board(conn, project, now)`), so a narrowed page builds two boards at most, an open one one.
- `factory_dashboard/planning.py`, `planning()`: build `desk(...)` once, keep it, and pass `"planning_count": len(waiting_for_you(groups))` in the context. `render` and `top_bar` in `factory_dashboard/app.py` already use a given `planning_count` and then build no desk: the Overview does the same (`planning_count` in `factory_dashboard/overview.py`).
- `factory_dashboard/templates/planning.html`: `#live-desk-coming` loses its `hx-get` and `hx-trigger`; `#live-desk`'s `hx-select-oob` also swaps the Coming part. Coming is drawn only when it has items, so swap its always-present wrapper (`#live-desk-coming:innerHTML`), so a plant appearing or leaving still shows within 5 s.
- Test that one GET of `/planning` calls `desk` once (patch it to count, as the tests count builds in F228's), and that the page has one 5-second poller of `/planning`. Keep the existing tests of Coming refreshing passing.

- Test the Board the same way: one GET of `/board` builds one board and one desk (patch `board` and `desk` in their modules to count).

### Done when
- one GET of `/planning` builds one desk, and the "Your desk" count and the top bar's Planning count are the same number as before
- one GET of `/board` builds one board and one desk, and the Planning tab shows the same count as before
- the page has a single poller of `/planning`, and Coming still appears, updates and disappears with it
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1662
gate_failures: []
tokens: 3566919
```
