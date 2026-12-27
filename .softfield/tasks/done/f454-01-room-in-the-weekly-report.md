---
id: f454-01-room-in-the-weekly-report
milestone: f454-in-the-weekly-report-say-how
area: factory
agent: lead
difficulty: 3
depends_on: []
files:
  - runner/allowance.py
  - runner/router.py
  - runner/planner_job.py
  - runner/prompts.py
  - factory_dashboard/reports.py
  - tests/factory_dashboard/test_reports.py
  - tests/runner/test_prompts.py
  - tests/runner/test_planner.py
tests:
  - tests/factory_dashboard/test_reports.py
  - tests/runner/test_prompts.py
  - tests/runner/test_planner.py
  - tests/runner/test_router.py
---

### Goal
The weekly report's brief says how many developer tickets Claude took because it had room, what they cost and how much of Claude's week was unused at its reset, and asks for one bullet that judges the 15 points.

### Context
Read "What I found" and D1 to D4 in `.softfield/cards/f454-in-the-weekly-report-say-how.md`. Write the tests first.
- **The mark:** `def route` in `runner/router.py` writes "as Claude has room" into the job's `routing_reason`. Move those words to a constant beside `ROOM` in `runner/allowance.py`, which imports nothing of ours, so `factory_dashboard/reports.py` can import it too. The reason's text doesn't change.
- **The numbers:** `claude_week` in `factory_dashboard/reports.py` (D2). The readings are in `usage_events` (kind `reading`, window `seven_day`, agents starting with `claude-`); `def latest_readings` in `runner/metrics.py` shows how they are read. The reset is the one from the Monday after `monday`, 00:00 local time, up to seven days later. Its jobs started in the seven days before it. Compare times as datetimes: their offsets differ. A job's dollars are `queries.dollars`.
- **Where it goes:** `def report_scopes` in `runner/planner_job.py` puts it on the whole factory's `Week` and on its `previous`. The Reports page doesn't compute it, as with `Week.lead`.
- **The words:** `def week_numbers` in `runner/prompts.py` writes the line and `def report_prompt` adds the ask, following `LAST_ATTEMPTS`. Dollars go through the helper `week_numbers` uses at the time (f441-01 may have renamed it).

### Done when
- with a reset on Monday 28 Dec 16:00 UTC, the week of 21 Dec counts a job started on Monday 28 Dec at 10:00 UTC, and not one started on Monday 21 Dec at 10:00 UTC
- a ticket with two such attempts, one failed, counts as one ticket, merged once, with both attempts' dollars; a Sonnet attempt without the mark isn't counted
- the unused share comes from the last reading before the reset, whichever Claude model's job read it: 72%, then 0%, then 48% gives 52% unused
- the brief's line has the tickets, the merged ones, the dollars, the share unused "at most", the last reading's day and time in local time, the reset's, and the week before's numbers; it says it covers Claude's own week
- the ask is one bullet under What changed, with D4's rule, and its "15 points" comes from `ROOM`
- a week with no such ticket still says 0 tickets and what was unused; one with no reading for its reset has neither the line nor the ask
- only the whole factory's numbers have the line, never a project's
- the router's reasons read as before: `tests/runner/test_router.py` keeps its assertions
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
