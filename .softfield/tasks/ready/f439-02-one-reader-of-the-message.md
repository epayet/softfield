---
id: f439-02-one-reader-of-the-message
milestone: f439-clean-ups-from-reviews-9
area: factory
agent: lead
difficulty: 2
refactor: true
depends_on: []
files:
  - runner/planner_job.py
  - tests/runner/test_planner_job.py
tests:
  - tests/runner/test_planner_job.py
  - tests/runner/test_loop.py
---

### Goal
One function reads the message a planner or a setup job answers, whether the owner's or the runner's.

### Context
D2 in `.softfield/cards/f439-clean-ups-from-reviews-9.md`. All the code is in `runner/planner_job.py`:
- `def _said` reads an owner's request. It learns to read the runner's message too, when `planner.look_of` finds one in the row's subject: its text, no comments, `build` and `lane` false, and the same `PlannerError` when the message is gone or isn't the runner's.
- `def run_planner` calls it for both kinds and drops its own copy. It still needs to know whether the row is a look (`looked`): for the prompt, for which messages it joins, and for the words on the desk.
- `def _setup_said` keeps its first round (a subject with no `#`: no message) and calls `_said` for the rest; pass it the row. `prompts.setup_prompt` takes the comments as a `dict`.
- `def _waiting` skips the runner's messages before it calls `_said`: keep that.

New tests go in `tests/runner/test_planner_job.py`, not in `tests/runner/test_loop.py`, which is close to its size limit.

### Done when
- `metrics.find_planner_message` and `metrics.find_request` are each called in one place in `runner/planner_job.py`
- a planner job and a setup job get the same prompt as before, for the owner's message and for the runner's
- new tests pin what nothing covers today: a setup row on the runner's message (`m1#m12`) carries its text as the runner's, and a planner row and a setup row whose message is gone each end with their note ("The planner's … can't run", "The setup's … can't run") and no Claude job
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
