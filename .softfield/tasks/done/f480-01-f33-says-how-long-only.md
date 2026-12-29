---
id: f480-01-f33-says-how-long-only
milestone: f480-the-planning-timing-slider-when-lead
area: factory
agent: lead
difficulty: 2
depends_on: []
files:
  - .softfield/tasks/ready/f33-01-activity-clock.md
  - .softfield/tasks/ready/f33-02-now-estimate.md
  - .softfield/cards/f33-overview-now-check-all-how-long.md
  - .softfield/cards/f480-the-planning-timing-slider-when-lead.md
tests:
  - tests/runner/test_tasks.py
---

### Goal
F33's waiting tickets make the Overview say how long the work it shows has been running, and no longer guess how long it has left.

### Context
Read D5 in `.softfield/cards/f480-the-planning-timing-slider-when-lead.md` and D1 to D3 in `.softfield/cards/f33-overview-now-check-all-how-long.md`. First look at which folder of `.softfield/tasks/` each F33 ticket is in: they may have run before this one.
- **f33-01 in `ready/`:** same id. It keeps `runs.activity_since`, its restoring by `doing`, and `LiveRun.since`. The `activity_spans` table and `typical_activity` go, from its Goal, Context and Done when.
- **f33-02 in `ready/`:** same id. Each card in Now, a job's or a run's, shows "Running for <time>" and no line about the time left; a run that holds or waits for Claude's limit shows none. `_typical` isn't moved, so `factory_dashboard/coming.py` and `tests/factory_dashboard/test_coming.py` leave its lists.
- **In `done/`, `blocked/` or `later/`:** leave that ticket alone, and write in F480's doc, under D5, what is still to take off the Overview.
- F33's doc: its Outcome, D1, D2, D3 and ticket table say the same as the tickets. Its Notes are the owner's words: leave them.
- Don't build F33's work here.

### Done when
- no F33 ticket still in `ready/` mentions an estimate, a time left, `activity_spans`, `typical_activity` or `_typical`, and each passes `softfield check-tickets`
- F33's doc says the same as its tickets, with its Notes unchanged
- no test is added: this is wording; the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
