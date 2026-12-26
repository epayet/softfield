---
id: f445-03-pick-own-module
agent: lead
refactor: true
milestone: f445-split-the-three-runner-modules-over
difficulty: 4
max_diff: 5000                      # a move counts its lines twice: removed and added
depends_on: [f445-02-runs-own-module]
commands: [cp, sed -i]
files:
  - runner/loop.py
  - runner/pick.py
  - runner/planner_job.py
  - runner/requests.py
  - AGENTS.md
  - .softfield/project.toml
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_pick.py
  - tests/runner/test_planner_job.py
  - tests/runner/test_requests.py
---

### Goal
Which ticket goes next, and what holds the others, lives in `runner/pick.py`, with its tests in `tests/runner/test_pick.py`, so the scheduler, the factory's plan and the planner's "where the work stands" read it from one module below them; nothing the runner does changes.

### Context
Read the Decisions in `.softfield/cards/f445-split-the-three-runner-modules-over.md` (D1–D9), and follow f445-02's commit.
- To move from `runner/loop.py`: `def choose_ticket`, `def held_developers`, `def _past_the_reserve`, `def _local`, `def _limit_ends`, `def _held`, `def _cards`, `def reserve_cards`, `def lane_with_escalated`, `def lane_reviews`, `def lane_checkpoints`, `def _holds_review`, `def last_resort_pick`, `def has_last_resort`, `def _dispatch_tickets`, `def _still_parked`.
- What stays, needing the session's turn: `def _next_task`, `def _uses_reserve`, `def _last_resort_turn`, the idle line, and a ticket file's moves (`def move_to_ready`, `def keep_blocked_work`, `def set_aside`).
- `runner/pick.py` sits above the job modules it reads (`in_lane` in `runner/review_job.py`) and must not import `runner/planner_job.py`: `def work_stands` there then imports `_dispatch_tickets` at its top, and that file's count in `[checks.imports_in_functions]` goes down by one.
- D6: three imports of `runner.milestone` inside functions move with their functions, from `runner/loop.py`'s count to a line for `runner/pick.py`.
- `runner/requests.py` reads `reserve_cards` as `loop.reserve_cards`: from `pick` now. `factory_dashboard/board.py` names it in a docstring.
- D5: the tests that call these functions move; those that drive `work_queue` or `run_projects` stay.
- D7: if `runner/loop.py` lands under 2,000 lines, it leaves `over_limit` here. Then D8, and item 1 of `AGENTS.md` if its words about `runner/loop.py` need it.

### Done when
- `runner/pick.py` holds those functions and imports neither `runner/loop.py` nor `runner/planner_job.py`
- the tests that call them are in `tests/runner/test_pick.py`, none renamed or edited beyond imports and patch targets
- `[checks.imports_in_functions]` counts one import fewer in total than before
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved `def` beside `runner/loop.py`
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
