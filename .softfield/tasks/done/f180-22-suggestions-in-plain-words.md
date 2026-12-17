---
id: f180-22-suggestions-in-plain-words
milestone: f180-how-does-one-mould-their-taste
difficulty: 2
depends_on: []
agent: lead
files:
  - runner/prompts.py
  - tests/runner/test_prompts.py
tests:
  - tests/runner/test_prompts.py
---

### Goal
The briefs that write memory suggestions ask for them in plain words: a rule a person can read without the code, with its reason, and code names only in brackets. They also answer a question about a suggestion with an example and, when it helps, a better line.

### Context
Read `.softfield/cards/f180-how-does-one-mould-their-taste.md` D16 and D18. Write the test first: `runner/` is protected.
- The briefs are `REVIEW` (and `REVIEW_FACTORY`, built from it), `REPORT` and `PLANNER` in `runner/prompts.py`, where each describes the suggestion line.
- Add to each, once: the owner reads a memory line before any job does, so write it as a rule in plain words with its reason; name code (a function, a file) only in brackets after the plain words. A lesson only the code can hold (which functions a new request kind must join, say) is a quoted plant for a check, not a memory line.
- Add to `PLANNER` only: a message that quotes a memory suggestion (it starts with `> Remember`, `> Forget` or `> Change`) is the owner asking about it. Answer what it means with a concrete example, say whether to keep it, and when it should read differently, give a `remember` point with the better line and say to drop the old one.

### Done when
- the three briefs ask for plain words, the reason, and code names only in brackets, and send a code-only lesson to a check
- `PLANNER` says how to answer a message about a suggestion
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
