---
id: f316-01-away-one-pass
milestone: f316-simpler-in-factory-dashboard-queries-py
difficulty: 2
files:
  - factory_dashboard/queries.py
tests:
  - tests/factory_dashboard/test_overview.py
---

### Goal
`away` in `factory_dashboard/queries.py` reads its jobs once, building one record per ticket, instead of four walks, a second query and a rescan of every job for each merged row.

### Context
Read Decision D1 in `.softfield/cards/f316-simpler-in-factory-dashboard-queries-py.md`, then `away` and `AwayTicket` in `factory_dashboard/queries.py` and the away tests in `tests/factory_dashboard/test_overview.py` (search `away`).
- Today `away` walks `jobs` for the last ended job of a done ticket, again for developer attempts, again for the earliest start, runs a second query for each ticket's `kind`, and for every merged row scans all jobs again for its developer outcomes.
- One loop over `jobs` fills a small per-ticket record (last ended job and its time, earliest start, developer outcomes); attempts are the number of outcomes. Take `t.kind` in the jobs query itself and drop the separate `kind` query.
- `AwayTicket`, `Away`, `_label`, `_display_name` and everything after the merged rows (failed jobs, escalations, owner items, Claude spend) stay as they are. No other function changes.
- This is a refactor: no behaviour changes, so no new test is needed; the away tests are the safety net.

### Done when
- every existing away test in `tests/factory_dashboard/test_overview.py` and `tests/factory_dashboard/test_queries.py` passes unchanged
- `away` runs one query on `jobs` and no separate query on `tickets`; nothing inside the merged rows reads `jobs` again
- `away` is shorter than today (about 20 lines)
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 938
gate_failures: []
tokens: 990378
```
