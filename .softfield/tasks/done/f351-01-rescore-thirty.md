---
id: f351-01-rescore-thirty
milestone: f351-why-are-there-rarely-tickets-developer
agent: lead
difficulty: 4
depends_on: []
files:
  - runner/planner.py
  - runner/planner_job.py
tests:
  - tests/runner/test_planner.py
  - tests/runner/test_planner_job.py
---

### Goal
Every planner job's "Where the work stands" ends with a short "How the scores played out" part: over the last 60 days, Qwen's first-attempt rate by difficulty, and lead tickets by difficulty with who took them and their dollars each.

(The file name is the first draft's: a planner job can't rename a file.)

### Context
Read "What a wrong difficulty costs" and D1, D2 in `.softfield/cards/f351-why-are-there-rarely-tickets-developer.md`. Follow how the median minutes reach the block: `ticket_minutes` and `work_stands` in `runner/planner_job.py`, `where_it_stands` in `runner/planner.py`. The tables are `tickets` (`kind`, `difficulty`) and `jobs` (`role` `developer` or `lead-ticket`, `attempt`, `outcome` `passed`, `agent`, `cost_usd`, `started`) in `runner/metrics.py`'s schema.
**Bands fixed in code (D2):** 1–2, 3, 4, 5–6, 7 and up. Developer: first attempts (`attempt` 1) by the local developer, merged / started. Lead: tickets, the agent that took most of them, and the summed `cost_usd` of their `lead-ticket` jobs per ticket.

### Done when
- the block ends with "How the scores played out (last 60 days):" and at most 6 lines, e.g. "Developer, Qwen's first attempt: 1–2 70% of 40 · 3 52% of 60 · 4 39% of 30 · 5–6 55% of 20" and "Lead: 1–4 Sonnet $0.40 a ticket (100) · 5–6 Opus $3.20 (45) · 7+ Opus $2.90 (12)"
- a band with no job is left out of its line; with no job at all in 60 days the part is one line saying so
- a test with jobs both inside and outside the 60 days counts only the inside ones, and one with two agents in a band names the one with more tickets
- a job without `cost_usd` counts as a ticket but adds no dollars
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
