---
id: f301-02-owner-rule-what-changed-first
milestone: f301-the-what-it-s-about-section
difficulty: 1
depends_on: []
agent: lead
files:
  - .softfield/project.md
tests:
  - tests/runner/test_memory.py
---

### Goal
Softfield's rule on what a milestone view shows first matches what the owner asked on F301: on a reviewed card, what changed comes first.

### Context
Read `.softfield/cards/f301-the-what-it-s-about-section.md` (D5). The rule is the bullet "Expected against actual, first" in `.softfield/project.md`. It was in the author's owner file until F180 moved it on 2026-12-09; don't add it back there.

Replace that whole bullet with this one, word for word:

> - **Expected against actual, first:** on a reviewed milestone, what changed comes first, with any Done when line not yet met at its head, then how to test it; the expected outcome and the rest of Done when fold behind them. Before the review, the expected outcome and Done when come first. Numbers, tickets and savings always come after. (owner, 2026-11-25, F301)

### Done when
- the bullet in `.softfield/project.md` reads as above, once, and the old wording is gone
- nothing else in the file changes, and no other file does
- no test is added or changed: this is wording, and no test reads the live `.softfield/project.md` (F388); `tests/runner/test_memory.py` still passes
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: blocked
reason: the lead ticket changed nothing
```

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
