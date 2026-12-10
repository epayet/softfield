---
id: f180-09-the-backfill
milestone: f180-how-does-one-mould-their-taste
difficulty: 7
depends_on: [f180-06-memory-page, f180-11-preferences-apart-from-craft]
agent: lead
files:
  - .softfield/memory/backfill.md
  - tests/runner/test_memory.py
tests:
  - tests/runner/test_memory.py
---

### Goal
Go through every lesson the factory has written so far and write the ones worth keeping, plus the stale lines of `owner.md`, as memory suggestions in `.softfield/memory/backfill.md`, for the owner to keep or drop one by one on the Memory page.

### Context
Read `.softfield/adr/59-the-factory-remembers-what-you-approve.md` items 1, 2 and 7, and `.softfield/cards/f180-how-does-one-mould-their-taste.md` D1 and D2. Take the time it needs: the owner asked for all of it.
- Sources: every review in `.softfield/reviews/` (the "How the work went" or "Lessons" part of each, 134 files), the learnings log in `.softfield/adr/02-software-factory.md`, the lead's narratives in `.softfield/sessions/` (`*-lead.md`), and the escalation.md lessons under `.softfield/var/runs/` where they exist.
- Check each lesson against today's files before suggesting it: `runner/instructions/author/owner.md`, `runner/instructions/lead.md`, `runner/instructions/task-writing.md`, `runner/instructions/author/known-range.md`, `runner/instructions/developer.md` and `.softfield/developer.md`, plus the checks in `runner/checks.py`. A lesson already held there, or turned into a check, is left out.
- Sort each lesson with D11's test ("would a different owner want this otherwise?"). A preference about working with the owner is a suggestion for `you`. Engineering taste true of any code is a suggestion for `engineering`. Softfield's own product taste is a suggestion for `softfield`. Craft any owner needs is no suggestion: list it under "For the shipped instructions" as a quoted plant line in the owner's voice, since it changes `runner/instructions/lead.md` through a Softfield card. A lesson for the local developer goes under "For the developers' notes", plain bullets, for the lead to place.
- Also read the preferences line by line: after f180-11, `runner/instructions/author/owner.md` and engineering.md beside it hold only them, and the owner's own copies in ~/.config/softfield/ when they exist, and suggest a Change or Forget for each line a later decision has overtaken. For example, "Product work is on hold (2026-10-04)" or a priority list whose items are done.
- Each suggestion is one quoted line in D1's form, with a plain line under it naming its sources (`From F290's and F143's reviews`). Group them under headings (Taste, Planning, Tickets, Reviews, The local model, Product). Keep owner.md with the kept lines under its 4,000-word budget: suggest Forgets to make room when needed.

### Done when
- `.softfield/memory/backfill.md` holds every suggestion, each naming its sources, and a test in `tests/runner/test_memory.py` parses every quoted line of it as a suggestion
- no suggestion repeats a rule today's files already hold
- the Memory page lists them all in Waiting for you
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
