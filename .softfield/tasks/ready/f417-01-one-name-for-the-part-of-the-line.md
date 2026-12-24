---
id: f417-01-one-name-for-the-part-of-the-line
milestone: f417-clean-ups-from-reviews-2
area: factory
difficulty: 3
agent: lead
refactor: true
depends_on: []
files:
  - runner/loop.py
tests:
  - tests/runner/test_loop.py
---

### Goal
`work_queue` takes one argument, `part`, that names the part of the line a turn runs, in place of `take_tickets`, `lane_only` and `starred_only`; the runner picks and runs exactly what it does today.

### Context
Decision D1 in `.softfield/cards/f417-clean-ups-from-reviews-2.md`. Both files are long: go to the places by name.
- `runner/loop.py`: `def work_queue` (the three switches, its docstring, and the six places in its body that read them) and `def project_round`, the only caller that passes them, through `run_projects`' `turn`, which hands its keywords on.
- `part` is a `Literal` type named `Part`, beside `work_queue`, with four values:
  - `"all"`, the default: every queued job and the tickets (today's defaults)
  - `"lane"`: the fast lane alone, its tickets included (`lane_only=True`)
  - `"starred"`: one starred thread's reply (`take_tickets=False, starred_only=True`)
  - `"queued"`: one queued job, no ticket (`take_tickets=False`)
- So "takes tickets" is `"all"` or `"lane"`, and "sees only part of the line" (the skipped job's test) is anything but `"all"`.
- `once`, `fill_gap`, `run_now`, `wait` and `reviews` stay as they are: they say how a turn runs, not which part of the line.
- `tests/runner/test_loop.py`: the direct calls, and the fakes that read the switches (`_turns` and the fake `work_queue` of the `run_projects` tests), whose own words become `part`'s.
- The trap: `test_a_lane_cards_checkpoint_runs_in_the_rounds_lane_pass` passes `lane_only=True` with `take_tickets=False`, which `project_round` never does and `part` can't say. With `part="lane"` the turn goes on after a queued job, and that test's fake `run_queued` leaves its row open, so it would loop for ever. End the turn in the fake (it records the row, then raises `_Ran`, which the test expects only when the card is in the lane); its assertion on `ran` stays.
- Ready tickets describe the old switches (bug-67 and f234-01 when this was planned): Grep `.softfield/tasks/ready/` and `.softfield/tasks/later/` for the three names and reword each to `part`, this ticket aside.

### Done when
- `take_tickets`, `lane_only` and `starred_only` are nowhere in `runner/`, `tests/` or another ready or later ticket
- `project_round` asks for the lane, the starred replies, the queued jobs, then the tickets, in the same order and with the same `once` and `fill_gap` as before
- `work_queue`'s docstring says what each part is, once, and keeps the reasons (F235 D1, F414 D1)
- no assertion in `tests/runner/test_loop.py` is removed or made weaker: only the arguments, the fakes and the one test above change
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
