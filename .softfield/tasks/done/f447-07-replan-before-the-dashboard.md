---
id: f447-07-replan-before-the-dashboard
agent: lead
milestone: f447-remove-the-imports-of-our-own
difficulty: 4
depends_on: [f447-06-ticket-checks-own-module, f446-07-developers-view-own-module]
files:
  - .softfield/cards/f447-remove-the-imports-of-our-own.md
  - .softfield/tasks/ready/f447-08-field-own-module.md
  - .softfield/tasks/ready/f447-09-plates-own-module.md
  - .softfield/tasks/ready/f447-10-web-own-module.md
  - .softfield/tasks/ready/f447-11-reports-page-own-module.md
  - .softfield/tasks/ready/f447-12-board-and-map-pages.md
  - .softfield/tasks/ready/f447-13-overview-and-planning-pages.md
  - .softfield/tasks/ready/f447-14-bar-own-module.md
tests:
  - tests/runner/test_tasks.py
---

### Goal
The dashboard's seven moves fit what F446 and the runner's half built: their function lists, order and counts are checked, fixed where wrong, and what was found is logged in the card doc (ADR 16 item 7).

### Context
Read the Decisions in `.softfield/cards/f447-remove-the-imports-of-our-own.md`, its Replan, F446's card doc in `.softfield/cards/` (its Decisions: it makes the meters', the away rows', the blocked tickets' and the developers' view's modules), then the imports of every module in `factory_dashboard/`.
- List every import of our own modules inside a function in `factory_dashboard/` as it stands, and the ticket that removes it: none is left over.
- Draw D2's order with today's modules, F446's included, and check that no reader needs one above it. Look at what `def desk` in `factory_dashboard/planning.py` reaches through its imports, since `render` needs it: nothing there may import `render`.
- Check that nothing `runner/prompts.py` and `runner/planner_job.py` import from `factory_dashboard/` leads back to them.
- For each ticket: does a function that moves call one that stays above it? Would a target file pass 1,800 lines, or its test file 3,600?
- Change only docs and tickets: no code. Log it under `## Replan (f447-07)` in the card doc, one line a ticket.

### Done when
- every import inside a function in `factory_dashboard/`, and the last one in `runner/planner_job.py`, is named by one ticket
- D2 in the card doc names every module of `factory_dashboard/`, in an order with no cycle
- `## Replan (f447-07)` in the card doc lists each ticket checked and what changed, or "unchanged"
- `tests/runner/test_tasks.py` passes, so every ready ticket passes pre-flight
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
