---
id: f484-03-runner-listed-proposal-written-once
milestone: f484-clean-ups-from-reviews-21
agent: lead
difficulty: 2
refactor: true
depends_on: []
files:
  - runner/planner.py
  - runner/planner_job.py
  - tests/runner/test_planner.py
  - tests/runner/test_planner_job.py
tests:
  - tests/runner/test_planner.py
  - tests/runner/test_planner_job.py
---

### Goal
One function builds the proposal the runner lists when the lead drew or wrote something without listing it.

### Context
D3 in `.softfield/cards/f484-clean-ups-from-reviews-21.md`.
- `def with_mockups` in `runner/planner.py` and `def _with_adr_00` in `runner/planner_job.py` each write out the same dict: id, kind, title, path and one key point titled "Listed by the runner". Only the values and the key point's text differ.
- Add `listed_by_runner` above `with_mockups` in `runner/planner.py`; it takes the id, kind, title, path and the key point's text. `runner/planner_job.py` calls it as `planner.listed_by_runner`.
- Each caller keeps its own rule for when to list one. A mock-up that comes back as the thread listed it before doesn't go through the function.
- The tests to extend: `test_a_mockup_the_reply_did_not_list_is_listed_by_the_runner` in `tests/runner/test_planner.py` and `test_a_setup_that_left_work_uncommitted_or_its_adr_unlisted_is_settled_by_the_runner` in `tests/runner/test_planner_job.py`. Nothing checks the key point's text today.

### Done when
- "Listed by the runner" is written once in `runner/`, in `listed_by_runner`
- the two tests named above also check the whole list of key points, text included, for the mock-up and for ADR 00
- existing assertions stay as they are
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
