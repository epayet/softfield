---
id: f328-01-blocked-count-from-the-list
milestone: f328-simpler-in-factory-dashboard-queries-py-2
agent: developer
difficulty: 1
depends_on: []
files:
  - factory_dashboard/queries.py
tests:
  - tests/factory_dashboard/test_overview.py
---

### Goal
`away()` in `factory_dashboard/queries.py` reads the blocked tickets once: the count is the length of the list, and the separate counting query goes.

### Context
Read `away()` in `factory_dashboard/queries.py` (near the end, after the `owner = conn.execute(...)` query). Today it runs `SELECT COUNT(*) ...` for `blocked` and then `SELECT t.ticket ...` with the same `WHERE` for `blocked_ids`; both read the same rows.
- Keep the `Away` dataclass, its `blocked` field and `away_every()` as they are: `factory_dashboard/templates/_partials/away.html` and `away_every()` read `away.blocked`.
- Pass `blocked=len(blocked_ids)` to `Away(...)` and delete the counting query and its `blocked` variable.
- A refactor with no change in behaviour: no new test. The existing away tests (`test_away_blocked_ids_links_in_summary` and the others named `test_away_*` in `tests/factory_dashboard/test_overview.py`) must still pass unchanged.

### Done when
- `away()` runs one query on blocked tickets, and `Away.blocked` equals `len(blocked_ids)`
- no test file is changed
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 486
gate_failures: []
tokens: 303138
```
