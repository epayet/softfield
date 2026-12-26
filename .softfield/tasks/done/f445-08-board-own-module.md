---
id: f445-08-board-own-module
agent: lead
refactor: true
milestone: f445-split-the-three-runner-modules-over
difficulty: 4
max_diff: 5000                      # a move counts its lines twice: removed and added
depends_on: [f445-07-threads-own-module]
commands: [cp, sed -i]
files:
  - runner/requests.py
  - runner/board.py
  - runner/threads.py
  - runner/pick.py
  - runner/loop.py
  - tests/runner/test_order.py
  - .softfield/project.toml
tests:
  - tests/runner/test_requests.py
  - tests/runner/test_board.py
---

### Goal
What the owner's requests do to the board (its order sent whole, a card first or last, the old numbers' move to the list, a card in or out of the fast lane) lives in `runner/board.py`, with its tests in `tests/runner/test_board.py`; nothing the runner does changes.

### Context
Read the Decisions in `.softfield/cards/f445-split-the-three-runner-modules-over.md` (D1–D9) and its Replan, and follow f445-07's commit.
- To move from `runner/requests.py`: from `def _commit_files` to the end of `def _card_reserve`: `def _commit_file`, `def _split_header`, the old numbers' readers, `class _Placed`, `def _board`, `def _open_bug`, `def _current`, `def _last`, `def _first`, `def _goes_first`, `def _bug_in_later`, `def _queue_last`, `def move_to_list`, `def _reorder`, `def _card_subject`, `def _card_marked`, `def _free_parked`, with their constants, `_BUILDING`, `_PLANNING`, `_MAX_ID` and `_MAX_DIFF` among them.
- What stays: `def _reserve` and `def _switch` (the owner's two switches), and `REORDER` and `RESERVE`, which the dashboard reads. `REPLACED` is `def apply_requests`'s alone: it stays too.
- `runner/order.py` keeps reading and writing the list file itself; `runner/board.py` is what a request does with it.
- `runner/board.py` may import `runner/threads.py` and `runner/pick.py`, never `runner/requests.py` or `runner/loop.py`. `def apply_owner_requests` in the loop imports `move_to_list` and `apply_requests` inside the function, which must stay there (both modules read `runner/milestone.py`, which imports the loop): one line, `from runner import board, requests`, so `runner/loop.py`'s count doesn't rise (D6).
- D5: the sections on `reorder`, `priority` and `reserve` on a card move.
- Then D8.

### Done when
- `runner/board.py` holds those functions and imports neither `runner/requests.py` nor `runner/loop.py`
- the tests about the order and the fast lane's mark are in `tests/runner/test_board.py`, none renamed or edited beyond imports and patch targets
- no count in `[checks.imports_in_functions]` rises
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved `def` or `class` beside `runner/requests.py`
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
