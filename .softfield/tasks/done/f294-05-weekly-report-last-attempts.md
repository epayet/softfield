---
id: f294-05-weekly-report-last-attempts
milestone: f294-this-was-a-suggestion-card-is
agent: lead
difficulty: 3
depends_on:
  - f294-01-sonnet-for-hard-developer-tickets
  - f59-03-weekly-report-job
files:
  - factory_dashboard/reports.py
  - runner/prompts.py
tests:
  - tests/factory_dashboard/test_reports.py
  - tests/runner/test_prompts.py
---

### Goal
Each weekly report says how the week's last attempts went: who took them, how many passed and what they cost, against the $1.59 per ticket before ADR 58.

### Context
Read ADR 58 item 7 in `.softfield/adr/58-sonnet-takes-what-qwen-would-fail.md` and D8 in `.softfield/cards/f294-this-was-a-suggestion-card-is.md`. Then read `week` and its dataclass in `factory_dashboard/reports.py`, and `REPORT` in `runner/prompts.py` (both from F59). `runner/**` is protected: tests first.
- A last attempt is a `jobs` row with role `last-attempt`. Group by its `agent`, and split Qwen's by whether a `direction` job by a Copilot agent on the same `ticket_id` started just before it ("after Copilot's direction") or not ("alone").
- The dollars count the last attempt's `cost_usd` plus the `escalation` jobs on the same ticket that followed it.

### Done when
- `week` returns, for a week with two Sonnet last attempts (one passed, one failed and escalated) one Qwen last attempt after a Copilot direction that passed, and one Qwen last attempt alone that failed, three rows: Sonnet with 2 attempts, 1 passed, its dollars plus the escalation's; Qwen after Copilot's direction with 1, 1 passed, $0; Qwen alone with 1, 0 passed
- a week with no last attempt returns no rows, and the report's text says nothing about them
- `REPORT` carries the rows as text and asks the read to compare them with $1.59 per ticket
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
