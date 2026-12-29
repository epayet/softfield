---
id: f478-01-one-way-to-keep-a-reply
milestone: f478-clean-ups-from-reviews-19
area: factory
agent: lead
difficulty: 2
refactor: true
depends_on: [f480-04-a-broken-reply-is-asked-again]
files:
  - runner/planner_job.py
  - tests/runner/test_planner_job.py
tests:
  - tests/runner/test_planner_job.py
  - tests/runner/test_loop.py
---

### Goal
One function reports what the lead's reply couldn't use, keeps its session and stores its message, for a planner job and a setup job alike.

### Context
D1 in `.softfield/cards/f478-clean-ups-from-reviews-19.md`. All the code is in `runner/planner_job.py`.
- `def run_planner` and `def run_setup` each hold the same four steps: the report's line for `reply.note`, the one for `reply.ignored`, `metrics.set_thread_session` when there is a session, and `metrics.add_planner_message` with the points and proposals. Only "The planner's" and "The setup's" differ.
- f480-04 changed how both read the reply: start from what it left. The stored message keeps the id of the job that wrote the reply, not of the turn that asked for it again.
- In `run_planner` the function runs after `_auto_merge`, and `_name_card` after the function, so the session report keeps its order.
- **Leave the desk's item and the notification in each job:** their words differ.

### Done when
- `metrics.add_planner_message` and `metrics.set_thread_session` are each called in one place in `runner/planner_job.py`, and so is each of the two report lines
- the thread stores the same text, points, proposals and job id as before, for both jobs, whether the reply reads, is broken or the job failed
- a new test pins what nothing covers today: a planner job whose reply has a part it couldn't use (a question with no options, as in `test_a_setups_reply_keeps_its_points_and_says_what_it_could_not_use`) says so in the session report as "The planner's reply on …", and stores the rest
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
