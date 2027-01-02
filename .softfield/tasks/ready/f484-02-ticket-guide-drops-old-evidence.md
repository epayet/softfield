---
id: f484-02-ticket-guide-drops-old-evidence
milestone: f484-clean-ups-from-reviews-21
agent: lead
difficulty: 1
refactor: true
depends_on: []
files:
  - runner/instructions/task-writing.md
tests:
  - tests/runner/test_prompts.py
---

### Goal
The guide to writing tickets no longer opens with evidence from 5 tasks or ends with a question from M2.

### Context
D2 in `.softfield/cards/f484-clean-ups-from-reviews-21.md`. In `runner/instructions/task-writing.md`:
- remove the paragraph that starts "**Evidence so far:** 5 tasks", with the blank line after it;
- remove the last section, "## Open questions", with its one bullet, so the file ends with the last bullet of "Lessons from F94".

Change nothing else: the M2 result stays under "Lessons from M2", and the current numbers are in the "At most four Done when lines" bullet. `tests/runner/test_prompts.py` already reads this file: no test needs a change, and none is added.

### Done when
- `runner/instructions/task-writing.md` holds neither "Evidence so far" nor "Open questions"
- its diff against main only removes lines
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
