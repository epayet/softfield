---
id: f446-10-review-job-tests
agent: lead
refactor: true
milestone: f446-split-the-six-test-files-over
difficulty: 4
max_diff: 6000                      # a move counts its lines twice: removed and added
depends_on: [f446-09-planner-job-tests]
commands: [cp, sed -i]
files:
  - tests/runner/conftest.py
  - .softfield/project.toml
  - .softfield/developer.md
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_review_job.py
---

### Goal
The tests of what a checkpoint and a stand-in checkpoint do move from `tests/runner/test_loop.py` to `tests/runner/test_review_job.py`; no test changes.

### Context
Read the Decisions in `.softfield/cards/f446-split-the-six-test-files-over.md` (D1–D8) and its Replan, and follow f446-09's commit. The code is `runner/review_job.py`.
- To move: from `test_a_checkpoint_runs_after_every_two_developer_merges` to `test_a_shadow_over_its_pace_is_skipped`, the last shadow test (the escalation tests after it, in the same section, are f446-12's); `test_the_checkpoint_after_sonnets_merges_goes_to_opus` and `test_the_checkpoint_after_local_merges_stays_on_sonnet`, under "routing"; `test_an_interrupted_checkpoints_findings_are_read_where_its_first_prompt_said`; the checkpoints of "support jobs are queued before they run" (queued with their merges, each batch its own stand-in, a recheck queued before ADR 53, a parked checkpoint that survives a restart); "ADR 38: no checkpoint on merges the milestone's review reads".
- Staying (D3): the pre-review's tests here are about when one runs; when a review or a checkpoint is due, in which lane it goes and what it waits for, since the scheduler decides those; the last attempt's and the escalation's queued rows, which the next two tickets take.
- The checkpoint's shadow is removed by another ready ticket, `f432-01-remove-the-checkpoint-shadow`: whichever runs first, move what is there.
- D4, D7 as f446-09 did.

### Done when
- each test named above is in `tests/runner/test_review_job.py`, none renamed or edited beyond imports and patch targets
- the folder's tests count the same before and after
- `tests/runner/test_review_job.py` is at most 4,000 lines
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved test beside its old file
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
