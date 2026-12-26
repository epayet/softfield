---
id: f447-05-requests-below-the-scheduler
agent: lead
refactor: true
milestone: f447-remove-the-imports-of-our-own
difficulty: 5
max_diff: 3000                      # a move counts its lines twice: removed and added
depends_on: [f447-04-due-reviews-own-module]
commands: [cp, sed -i]
files:
  - runner/loop.py
  - runner/requests.py
  - runner/approvals.py
  - runner/planting.py
  - runner/board.py
  - runner/ticket_moves.py
  - runner/switches.py
  - runner/waits.py
  - runner/runs.py
  - runner/planner_job.py
  - runner/cli.py
  - .softfield/project.toml
tests:
  - tests/runner/test_requests.py
  - tests/runner/test_loop.py
  - tests/runner/test_ticket_moves.py
  - tests/runner/test_switches.py
  - tests/runner/test_waits.py
  - tests/runner/test_planner_job.py
---

### Goal
The scheduler, a wait, a run's opening and the planner job import the owner's requests at the top of their files, because the requests no longer import any of them; nothing the runner does changes.

### Context
Read the Decisions in `.softfield/cards/f447-remove-the-imports-of-our-own.md` (D1–D8), and follow f447-04's commit. Three small moves, each ending one cycle:
- **A ticket file's moves,** from `runner/loop.py` to `runner/ticket_moves.py`: `def move_to_ready`, `def keep_blocked_work`, `def set_aside` and `def _move_alone`. `def set_aside_unreadable` stays (it takes the session) and imports the last. The requests then don't import the loop, and `def take_pauses` and `def apply_owner_requests` in the loop import them at the top.
- **The switches and pauses,** from `runner/requests.py` to `runner/switches.py`: `def _switch`, `def _pause`, `def take_pauses`, `def take_switches`, with `def _what`, `def _commits`, `_STATE_ONLY` and `SENT_SINCE`; `_SWITCHED` is in `runner/threads.py` since f445-07, and the new module imports it from there. The new module imports `runner/session.py`, never the requests or the waits: a request kind it needs is defined there and named again in `runner/requests.py`, where the dashboard reads the kinds. `def _take_switches` in `runner/waits.py` imports it at the top.
- **The plan branch caught up,** from `runner/planner_job.py` to `runner/approvals.py`: `def catch_up_plan`. The approvals then don't import the planner job, and `def _auto_merge` there imports `auto_merge` and `catch_up_plan` at the top.
- `offer_missed_steps` in `runner/runs.py` then imports `runner/planting.py` at the top.
- D7: 5 imports fewer; `runner/waits.py` leaves the table. Then D8.

### Done when
- none of `runner/requests.py`, `runner/approvals.py`, `runner/board.py` and `runner/planting.py` imports `runner/loop.py`, and `runner/approvals.py` doesn't import `runner/planner_job.py`
- the table's total is 5 lower
- the tests that call the moved functions are in the new modules' test files, none renamed or edited beyond imports and patch targets
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
