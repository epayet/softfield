---
id: f386-01-a-job-says-why-it-goes-here
milestone: f386-why-did-the-runner-start-planner
difficulty: 2
depends_on: []
agent: lead
area: factory
files:
  - runner/dispatch.py
  - runner/loop.py
tests:
  - tests/runner/test_loop.py
---

### Goal
On the queue page, a queued job's Why here says the rule that puts it there, not its What a second time.

### Context
Read `.softfield/cards/f386-why-did-the-runner-start-planner.md` (Today, Done when, D1).
- In `_project_plan` (`runner/loop.py`, its inner `plan_line`), a queued job's `dispatch.PlanLine` takes `line.pick.reason` as both its title and its reason, so a planner row reads "What: your message on F180 · Why here: your message on F180". The queue page (`factory_dashboard/templates/queue.html`) shows `r.reason` under Why here and in the row's summary line; it needs no change.
- The order these sentences explain is `dispatch.plan`'s: the lane's rows and tickets, then `PLANNING` (planner, setup), then the other `KINDS`, then tickets. A lane ticket's reason already starts with "fast lane, " (`_ticket_line`).
- Add `WHY_HERE` beside `KINDS` in `runner/dispatch.py`: planner and setup "your conversations go before every ticket; only the fast lane goes first"; escalation and last attempt "a ticket's own work goes before the tickets"; checkpoint, report and review "queued jobs go before the tickets". The pre-review line (`PRE_REVIEW_REASON`) stays as it is.

### Done when
- `factory_plan`'s line for a queued planner job has its row's reason as `title` and `WHY_HERE[PLANNER]` as `reason`; the same for an escalation and a review, each with its own sentence
- a queued escalation about a fast-lane ticket has a reason starting "fast lane, "
- a kind missing from `WHY_HERE` keeps its row's reason
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
