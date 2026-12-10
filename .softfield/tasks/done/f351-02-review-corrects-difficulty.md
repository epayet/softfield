---
id: f351-02-review-corrects-difficulty
milestone: f351-why-are-there-rarely-tickets-developer
agent: lead
difficulty: 1
depends_on: [f351-01-rescore-thirty]
files:
  - runner/instructions/task-writing.md
tests:
  - tests/runner/test_config.py
---

### Goal
The rubric in `task-writing.md` says what a ticket's difficulty decides, and no longer asks the review for an after-the-fact correction it never makes.

(The file name is the first draft's: a planner job can't rename a file.)

### Context
Read "What a wrong difficulty costs" and D3, D4 in `.softfield/cards/f351-why-are-there-rarely-tickets-developer.md`, and the "Difficulty (ADR 14 item 5)" section of `runner/instructions/task-writing.md`. Keep the rubric tables as they are; `difficulty_corrected:` stays in `runner/instructions/task-format.md` (D3).

### Done when
- the Difficulty section has at most three new lines: on a lead ticket the number picks the agent (Sonnet up to 4, about $0.45; Opus from 5, about $3.20), so score the 4/5 line from the rubric, not from the price; on a developer ticket it decides nothing at run time, only whether to split; and the planner's "How the scores played out" lines show what each score led to
- the sentence asking the lead to set `difficulty_corrected:` at review is gone, and the rest of the section is unchanged
- `tests/runner/test_config.py`, which reads the instructions, still passes (no new test: the change is to instructions only)
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
