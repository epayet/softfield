---
id: f180-03-reviews-and-replies-suggest
milestone: f180-how-does-one-mould-their-taste
difficulty: 4
depends_on: [f180-01-memory-lines-and-keep]
agent: lead
files:
  - runner/prompts.py
  - runner/planner.py
  - runner/instructions/lead.md
  - tests/runner/test_prompts.py
  - tests/runner/test_planner.py
tests:
  - tests/runner/test_prompts.py
  - tests/runner/test_planner.py
---

### Goal
Reviews and planner replies suggest memory lines: a review's "How the work went" may end a lesson with a quoted Remember, Forget or Change line, and a planner reply may carry a point whose outcome is `remember`.

### Context
Read `.softfield/cards/f180-how-does-one-mould-their-taste.md` D1 and D5, and `.softfield/adr/59-the-factory-remembers-what-you-approve.md` item 2. Write the tests first.
- The review's brief is `REVIEW` in `runner/prompts.py` (heading 8), and `REVIEW_FACTORY` follows from it. Add: at most two suggestions per review, scope `everywhere` or the project's name, in the owner's voice as a rule, a lesson that can be a check is a quoted plant for that check instead, and craft that any owner would want the same way is a quoted plant for a Softfield card, never a Remember (ADR 59 item 8).
- The planner's brief is `PLANNER` (and `PLANNER_GENERAL`), with its outcome list in the block's example. Add `remember`: a point with that outcome carries one suggestion line in its `action`. Use it when the owner says "always", "never" or "from now on", or corrects the lead the same way twice.
- `parse_reply` in `runner/planner.py` reads the block: accept the new outcome, and keep a `remember` point whose `action` isn't a suggestion as an `info` point, with the reply's note saying why.
- `lead.md`'s "Sign-off sheet" item 8 gets the same rule in one sentence, since a terminal review reads it.

### Done when
- `REVIEW`, `REVIEW_FACTORY` and `PLANNER` describe the suggestion line and its limits, and the outcome list includes `remember`
- a reply whose point has outcome `remember` and a valid line keeps that point as it is
- one whose line doesn't parse turns into an `info` point, and the reply's note says so
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
