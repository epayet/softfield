---
id: f447-12-board-and-map-pages
agent: lead
refactor: true
milestone: f447-remove-the-imports-of-our-own
difficulty: 4
max_diff: 2000                      # a move counts its lines twice: removed and added
depends_on: [f447-11-reports-page-own-module]
commands: [cp, sed -i]
files:
  - factory_dashboard/board.py
  - factory_dashboard/board_page.py
  - factory_dashboard/line.py
  - factory_dashboard/line_page.py
  - factory_dashboard/app.py
  - .softfield/project.toml
  - .softfield/developer.md
tests:
  - tests/factory_dashboard/test_board.py
  - tests/factory_dashboard/test_board_page.py
  - tests/factory_dashboard/test_line.py
  - tests/factory_dashboard/test_line_page.py
---

### Goal
The Board and the floor map are drawn in `factory_dashboard/board_page.py` and `factory_dashboard/line_page.py`; `factory_dashboard/board.py` and `factory_dashboard/line.py` only read, so the map imports the board at its top; both pages show the same.

### Context
Read the Decisions in `.softfield/cards/f447-remove-the-imports-of-our-own.md` (D2–D8), and follow f447-11's commit.
- From `factory_dashboard/board.py` to `factory_dashboard/board_page.py`: `router`, `def board_page`, `def _hours` if only it uses it.
- From `factory_dashboard/line.py` to `factory_dashboard/line_page.py`: `router`, `def line_redirect`, `def floor_map`, `def line_replay`, `def line_live`, `def _moment`, `def _context`, and `def replay` with what only it uses if nothing below needs it.
- What stays in `factory_dashboard/line.py`: `def live_line` and what it counts with, `def glance`, and `def chosen_stretch`, `def stretches` and `def remember_look`, which other pages read.
- `def live_line` then imports `board` at the top: `factory_dashboard/board.py` imports nothing of the map since f447-08. The page imports the desk and the map at its top.
- D6: many tests patch `factory_dashboard.line.live_line` or call the real one: a page that from-imports it is patched where it calls it. `tests/factory_dashboard/test_board.py` patches `planning.desk` too.
- D5: a test that opens `/board` or `/line` to check what the reader counted stays in the reader's file. Three imports go, and both readers leave the table. Then D8: `.softfield/developer.md` says `live_line` imports the board inside the function.

### Done when
- `factory_dashboard/board.py` and `factory_dashboard/line.py` import neither `render` nor `factory_dashboard/app.py`
- the table's total is 3 lower
- no test is renamed or edited beyond imports and patch targets, and the folder's tests count the same before and after
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
