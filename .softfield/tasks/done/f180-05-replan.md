---
id: f180-05-replan
milestone: f180-how-does-one-mould-their-taste
difficulty: 2
depends_on: [f180-01-memory-lines-and-keep, f180-03-reviews-and-replies-suggest]
agent: lead
files:
  - .softfield/cards/f180-how-does-one-mould-their-taste.md
  - .softfield/tasks/ready/f180-06-memory-page.md
  - .softfield/tasks/ready/f180-07-memory-plate-on-the-thread.md
  - .softfield/tasks/ready/f180-09-the-backfill.md
tests:
  - tests/runner/test_tasks.py
---

### Goal
Check F180's Decisions and its waiting tickets against what f180-01 and f180-03 built, and fix them before they run (ADR 16 item 7).

### Context
Read `.softfield/cards/f180-how-does-one-mould-their-taste.md`, runner/memory.py (f180-01's new module), `runner/requests.py` and `runner/planner.py` as merged, and each ready `f180-` ticket.
- Compare every name, id form and source the tickets rely on (the line form, ids, scope, the request's value, how a planner reply's `remember` point is stored) with the code. Correct the tickets' Context and Done when, and the card's Decisions, where they differ.
- Log what you changed under a `## Replan (f180-05)` heading in the card doc. Change no code.

### Done when
- every waiting `f180-` ticket names only functions, fields and paths that exist or that its own `files:` create
- the card's Decisions match the code, and the log says what changed (or "nothing")
- `softfield check-tickets` passes on every waiting `f180-` ticket
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
