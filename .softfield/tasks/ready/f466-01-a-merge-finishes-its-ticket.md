---
id: f466-01-a-merge-finishes-its-ticket
milestone: f466-clean-ups-from-reviews-15
agent: lead
difficulty: 3
refactor: true
depends_on: []
files:
  - runner/ticket_checks.py
  - runner/developer_job.py
  - runner/lead_job.py
  - tests/runner/test_lead_job.py
tests:
  - tests/runner/test_lead_job.py
  - tests/runner/test_developer_job.py
  - tests/runner/test_ticket_checks.py
  - tests/runner/test_loop.py
---

### Goal
`merge_ticket` does all that follows a ticket's merge: it records the ticket, rates it and deletes its branch, so no caller has to.

### Context
D1 in `.softfield/cards/f466-clean-ups-from-reviews-15.md`.
- `def merge_ticket` in `runner/ticket_checks.py` gains `by`, the id of the agent the merge is credited to, and returns the commit alone. After the squash, in today's order: `record_ticket` with `merged_by` and `commit`, `rate_finished`, then the branch deleted. Both functions are imported there already.
- Its three callers drop those steps: `def _merge` in `runner/developer_job.py`, `def _settle_lead_task` and `def _finish_branch` in `runner/lead_job.py`. `_finish_branch` still adds the escalation's note to the report.
- `def _settle_escalation` in `runner/lead_job.py` keeps its own `record_ticket` and `rate_finished`: an "implemented" escalation has no branch to squash.
- `test_a_skip_is_too_late_once_an_escalations_work_goes_to_main` in `tests/runner/test_lead_job.py` patches `rate_finished` in `runner/lead_job.py`; its "finish" case now goes through `runner/ticket_checks.py`. Patch both places and leave what it asserts.
- Remove the imports nothing uses any more.

### Done when
- a merged ticket is recorded, rated and its branch deleted in `merge_ticket` only, for a developer's merge, a lead ticket's and a finished escalation's
- existing tests keep their assertions; only the patched path above changes
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
