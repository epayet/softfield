---
id: f319-01-old-words-in-the-tests
milestone: f319-when-a-ticket-renames-a-label
agent: lead
difficulty: 2
depends_on: []
files:
  - runner/instructions/task-writing.md
  - .softfield/developer.md
tests:
  - tests/runner/test_tasks.py
---

### Goal
A ticket that renames or removes words on a page names the tests still holding the old words, and the developer's note on old assertions covers a renamed label.

### Context
Read "Plan" and D1 to D3 in `.softfield/cards/f319-when-a-ticket-renames-a-label.md`. The story: `.softfield/tasks/done/f297-01-stack-plant-asks-the-lead.md` said only "update the tests that name the old labels", and its review (`.softfield/reviews/f297-the-plant-a-card-for-a.md`, "How the work went") fixed three negative checks on the old label.
- **D1:** one bullet under "Before committing a spec" in `runner/instructions/task-writing.md`, after the f185-01 bullet and in its style (the rule, then the dated story in one sentence).
- **D2:** in `.softfield/developer.md`, reword note 14's first line only as D2 says and add `"old label" not in` to its grep examples. The notes stay at 15; keep every other line as it is.
- This ticket edits no code: its test file is listed only for the standing gates; no test is added.

### Done when
- `runner/instructions/task-writing.md` has the D1 bullet, naming f297-01
- `.softfield/developer.md` note 14 covers a renamed label, and the file still has exactly 15 numbered notes
- all gates pass (see `docs/workflow.md`)
