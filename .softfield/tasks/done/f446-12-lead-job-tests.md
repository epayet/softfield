---
id: f446-12-lead-job-tests
agent: lead
refactor: true
milestone: f446-split-the-six-test-files-over
difficulty: 4
max_diff: 5000                      # a move counts its lines twice: removed and added
depends_on: [f446-11-developer-job-tests]
commands: [cp, sed -i]
files:
  - tests/runner/conftest.py
  - .softfield/project.toml
  - .softfield/developer.md
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_lead_job.py
---

### Goal
The tests of what a lead ticket and an escalation go through move from `tests/runner/test_loop.py` to `tests/runner/test_lead_job.py`; no test changes.

### Context
Read the Decisions in `.softfield/cards/f446-split-the-six-test-files-over.md` (D1–D8) and its Replan, and follow f446-11's commit. The code is `runner/lead_job.py`.
- To move: a lead ticket that merges, its commands and its checks, one that fails and keeps its branch; "the lead looks at a blocked ticket"; an escalation's decision, its note, its limits, its resume, a requeue and its repair turn; the lead's half of "building on the work"; the prompt a lead ticket starts with and the language guide it reads; the agent its difficulty routes to and the step up to Opus; "recovery after an interruption" where the job is a lead ticket's.
- Also to move: `test_an_escalation_parked_after_its_decision_keeps_it_for_the_resume` and `test_an_escalation_resumed_in_a_new_run_writes_its_decision_where_its_first_prompt_said`, under "A card may use Claude's reserve"; from "the database's projects and tickets", everything from `test_a_merged_lead_ticket_is_merged_by_claude` on; the console's blocked lead ticket.
- Staying (D3): when a lead ticket may start (the pace, the reserve, the lane).
- D4, D7 as f446-09 did.
- D6: if this brings `tests/runner/test_loop.py` to 4,000 lines or under, it leaves `over_limit` here.

### Done when
- each test named above is in `tests/runner/test_lead_job.py`, none renamed or edited beyond imports and patch targets
- the folder's tests count the same before and after
- `tests/runner/test_lead_job.py` is at most 4,000 lines
- no ticket in `.softfield/tasks/ready/` or `.softfield/tasks/later/` names a moved test beside its old file
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
