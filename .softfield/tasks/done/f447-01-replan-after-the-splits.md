---
id: f447-01-replan-after-the-splits
agent: lead
milestone: f447-remove-the-imports-of-our-own
difficulty: 3
depends_on: [f445-10-planting-own-module]
files:
  - .softfield/cards/f447-remove-the-imports-of-our-own.md
  - .softfield/tasks/ready/f447-02-small-cycles.md
  - .softfield/tasks/ready/f447-03-card-docs-own-module.md
  - .softfield/tasks/ready/f447-04-due-reviews-own-module.md
  - .softfield/tasks/ready/f447-05-requests-below-the-scheduler.md
  - .softfield/tasks/ready/f447-06-ticket-checks-own-module.md
tests:
  - tests/runner/test_tasks.py
---

### Goal
The runner's five moves fit what F445 built: their function lists, files and counts are checked, fixed where wrong, and what was found is logged in the card doc (ADR 16 item 7).

### Context
Read the Decisions in `.softfield/cards/f447-remove-the-imports-of-our-own.md`, F445's card doc in `.softfield/cards/` (its Decisions, Replan and As built), then `[checks.imports_in_functions]` in `.softfield/project.toml`.
- List every import of our own modules inside a function in `runner/` as it stands, and the ticket that removes it. One that no ticket names goes to the ticket whose move frees it.
- For each of the five tickets: is every function its Context names where it says? Does a function it moves call one that stays above it? By D4 that one goes down too, or the function stays.
- For ticket 5: do F445's four request modules import `runner/loop.py`, `runner/planner_job.py` or F445's module of a run's life, and for what?
- Change only docs and tickets: no code. Log it under `## Replan (f447-01)` in the card doc, one line a ticket, as `.softfield/cards/f290-runner-loop-py-is-6-500.md` does under its Replan.

### Done when
- every import inside a function in `runner/` is named by one ticket, or is one of the two kept on purpose
- `## Replan (f447-01)` in the card doc lists each ticket checked and what changed, or "unchanged"
- `tests/runner/test_tasks.py` passes, so every ready ticket passes pre-flight
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
