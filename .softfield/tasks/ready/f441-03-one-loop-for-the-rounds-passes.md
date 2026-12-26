---
id: f441-03-one-loop-for-the-rounds-passes
milestone: f441-clean-ups-from-reviews-10
area: factory
agent: lead
difficulty: 3
refactor: true
depends_on: []
files:
  - runner/loop.py
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_developer_job.py
---

### Goal
`project_round` runs its passes through one loop; the runner picks and runs exactly what it does today.

### Context
D3 in `.softfield/cards/f441-clean-ups-from-reviews-10.md`. All the code is `def project_round` in `runner/loop.py`.
- Six loops there do the same: give each session a turn, and return at the first that restarts or ran. They are the setups, the lane, the starred replies, the queued jobs, the tickets, and the tickets that fill the gap. List them as passes in order, each its sessions and its turn's arguments, and run them in one loop.
- The arguments are passed on as they stand on main when this runs: f417-01 renames some of them.
- **Traps:** whether a session is being set up (`setting_up`) is asked just before that session's turn, not for all of them up front. `held` is read once, before the first pass. While held, the queued pass is the only one, and the round then returns with no pre-review.
- Not a copy: the Run this now loop, which asks again before each turn whose row is named. It stays, as do the last check for a Run this now and `_pre_review_round`.
- Keep the docstring's reasons (F277 D1, F235 D1, F414 D1, F279 D5, F315 D1), and the comment on why the gap pass comes last.

### Done when
- "if restart or ran" appears at most twice in `project_round` and its helper together: once for Run this now, once for the passes
- the passes keep their order, their arguments and which of them a pause skips
- `runner/loop.py` is shorter than before
- no test in `tests/runner/test_loop.py` changes
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
