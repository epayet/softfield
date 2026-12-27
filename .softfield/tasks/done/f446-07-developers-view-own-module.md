---
id: f446-07-developers-view-own-module
agent: lead
refactor: true
milestone: f446-split-the-six-test-files-over
difficulty: 4
max_diff: 4000                      # a move counts its lines twice: removed and added
depends_on: [f446-06-blocked-own-module]
commands: [cp, sed -i]
files:
  - factory_dashboard/board.py
  - factory_dashboard/dev_work.py
  - tests/factory_dashboard/conftest.py
  - .softfield/project.toml
  - .softfield/developer.md
tests:
  - tests/factory_dashboard/test_board.py
  - tests/factory_dashboard/test_dev_work.py
  - tests/factory_dashboard/test_order.py
---

### Goal
What a card holds for the developers is worked out in `factory_dashboard/dev_work.py`, with its tests in `tests/factory_dashboard/test_dev_work.py`, and the ordering script has its tests in `tests/factory_dashboard/test_order.py`; the board shows the same.

### Context
Read the Decisions in `.softfield/cards/f446-split-the-six-test-files-over.md` (D1–D8), and follow f446-03's commit.
- To move from `factory_dashboard/board.py`: `class DevWork`, `def _developer_ticket`, `def _dev_resolver`, `def _dev_work`. `def _developer_totals` reads `class Card`, so it stays on the board (D5: the new module never imports the board).
- Tests to move from `tests/factory_dashboard/test_board.py` to `tests/factory_dashboard/test_dev_work.py`: "the developers' line (F146 D1-D4)" and "the developer's view (f146-02 …)", with their helpers.
- To `tests/factory_dashboard/test_order.py` (`factory_dashboard/static/order.js`, ADR 68): `test_the_shared_order_script_works_on_a_blank_page_alone`, and of "moving cards and sending the order (f15-04)" the drag, the menu's moves, Cancel, the scroll at the edge and the sends. A test of a card's own actions, of the field refreshing by itself or of Find stays: `factory_dashboard/static/board.js` shares the board's file.
- D4: `read`, `write`, `card` and the drag's helpers are used on both sides.

### Done when
- `factory_dashboard/dev_work.py` holds those and doesn't import `factory_dashboard/board.py`
- the tests are in their new files, none renamed or edited beyond imports and patch targets, and the folder's tests count the same before and after
- `tests/factory_dashboard/test_board.py` is under 4,000 lines and off `over_limit`
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved `def`, `class` or test beside its old file
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
