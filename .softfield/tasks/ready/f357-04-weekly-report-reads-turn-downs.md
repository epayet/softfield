---
id: f357-04-weekly-report-reads-turn-downs
milestone: f357-i-currently-just-ignore-the-ideas
difficulty: 2
depends_on: [f357-03-reviews-read-your-answers, f180-08-weekly-report-suggests]
agent: lead
files:
  - runner/prompts.py
  - runner/review_job.py
  - tests/runner/test_prompts.py
tests:
  - tests/runner/test_prompts.py
---

### Goal
Stretch: the weekly report reads the week's turned-down ideas, so a pattern in the owner's reasons can become a Remember line they keep or drop.

### Context
Read `.softfield/cards/f357-i-currently-just-ignore-the-ideas.md` (Plan, D4) and `.softfield/cards/f180-how-does-one-mould-their-taste.md` (D1, D5).
- The weekly report's brief is `REPORT` in `runner/prompts.py` (f59-03), and its Memory section came with f180-08. Give it the week's answers from `idea_answers` (`runner/review_job.py`, f357-03), across every project.
- Ask for at most one Remember line from them, only when two or more reasons say the same thing; none otherwise.

### Done when
- `REPORT` lists the week's turned-down ideas with their reasons, and asks for a Remember line only for a repeated reason
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
