---
id: f314-05-meter-says-copilot-ran-unread
milestone: f314-if-copilot-has-pacing-logic-it
difficulty: 2
depends_on: []
files:
  - factory_dashboard/overview.py
  - factory_dashboard/templates/_partials/allowance.html
tests:
  - tests/factory_dashboard/test_overview.py
---

### Goal
When Copilot has run since its last reading but no new reading came, its month meter says so, instead of looking as if Copilot hasn't been used.

### Context
Read "Copilot's reading stopped (2026-12-01)" in `.softfield/cards/f314-if-copilot-has-pacing-logic-it.md`. `_agent_allowances` in `factory_dashboard/overview.py` sets the status "reset since, no new reading" (`RESET_SINCE`) or "no data yet" (`NO_DATA`) from the latest reading alone. Copilot's jobs are rows in `jobs` whose `agent` starts with `copilot-`, with `started` and `ended` times. `factory_dashboard/templates/_partials/allowance.html` shows the status as a `warnline`. This changes words only: the meter's look stays.

### Done when
- for Copilot's month, when one or more Copilot jobs ended after the latest reading (or there is no reading at all), the status reads "Copilot ran N times since, but its usage couldn't be read", with the latest reading's time beside it as now
- with no Copilot job since the reading, the status words are as before; Claude's meters are unchanged
- the listed `tests:` pass, and fail without the change

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2146
gate_failures: []
tokens: 4104836
```
