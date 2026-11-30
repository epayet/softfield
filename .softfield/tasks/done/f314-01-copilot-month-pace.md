---
id: f314-01-copilot-month-pace
milestone: f314-if-copilot-has-pacing-logic-it
difficulty: 3
depends_on: []
files:
  - factory_dashboard/overview.py
tests:
  - tests/factory_dashboard/test_overview.py
---

### Goal
The Overview knows Copilot's month pace as the runner decides it, and Copilot's month meter has an "at this rate" line and ghost like Claude's.

### Context
Read D1 and D2 in `.softfield/cards/f314-if-copilot-has-pacing-logic-it.md`. Follow `claude_pace` in `factory_dashboard/overview.py` (it builds Claude's week from the readings with `waits._windows_from` and `waits._rested`, then words a `WeekPace`); the runner builds Copilot's windows the same way in `runner/waits.py` `agent_windows`, and holds a pre-review to the pace line in `runner/router.py` `stand_in(paced=True)`. The pace functions are in `runner/allowance.py` (`pace_line`, `in_sweep`, `answer`, `lead_goes_at`, `MONTH`). The "at this rate" words and ghost are `_rate_line` and `forecast`, called from `_agent_allowances` for Claude only today. The overview's context is built where `"pace": pace.week` is set. Existing pace tests to follow: `test_on_pace_the_week_shows_the_post_and_on_pace_but_no_plate` and the ones around it in `tests/factory_dashboard/test_overview.py`. Drawing it on the page is f314-02's: this ticket changes no template.

### Done when
- `copilot_pace(conn, now)` returns a `WeekPace`: `"on"` with `post` equal to `allowance.pace_line` of Copilot's month over its capacity, under the line; `"over"` with `until` from `allowance.lead_goes_at` when `allowance.answer` (no reserve) refuses the month; `"last"` with no post in the month's last 10%; None with no Copilot reading, a reading whose reset has passed, or after a refusal while it rests
- Copilot's month row from `agent_allowances` has `rate`, `rate_out` and `ahead` on a fresh reading, computed over `allowance.MONTH`; Claude's rows are unchanged
- the overview's context carries `"copilot_pace"`
- the listed `tests:` pass, and fail without the change

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 767
gate_failures: ['stopped', 'all-tests']
tokens: 1573189
```
