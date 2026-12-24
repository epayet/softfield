---
id: f331-01-resumed-jobs-keep-their-paths
milestone: f331-a-claude-job-that-resumes-after
agent: lead
difficulty: 2
depends_on: []
files:
  - runner/session.py
  - tests/runner/test_loop.py
  - tests/runner/test_milestone.py
tests:
  - tests/runner/test_loop.py
  - tests/runner/test_milestone.py
---

### Goal
A Claude job resumed after a limit or an interruption writes its files where its first prompt said, so a resumed escalation's decision is read again.

### Context
Read `.softfield/cards/f331-a-claude-job-that-resumes-after.md` ("What happens today", D1, D2).
- `runner/session.py`: remove `RUN_FOLDER_NOTE` and the line in `call_claude` that adds it to `resume_prompt`, and the comment above it. Leave `_bring_findings` in `runner/milestone.py` as it is: it is what still brings a resumed review's findings to this run's folder.
- `tests/runner/test_milestone.py`, `test_a_resumed_review_is_told_its_runs_folder_and_its_findings_are_found_in_the_old_one`: drop the assertion on the prompt's ending and rename the test to say the findings are found in the old folder; the rest stays.
- `tests/runner/test_loop.py`: a new test beside `test_an_escalation_parked_after_its_decision_keeps_it_for_the_resume`, where the escalation parks before writing anything and its resume runs in a later `run_session` (a new run's folder). The resumed job writes its decision file (`_decides`) in the folder its first prompt named, and the ticket ends as that decision says. Also assert the resumed prompt says nothing about another run's folder.

### Done when
- no prompt the runner sends tells a job to move its files to another folder
- a parked escalation resumed in a new run has its decision read from the ticket's logs folder
- a resumed review's findings left in the earlier run's folder are still moved and read
- the listed `tests:` pass, and the new escalation test fails without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
