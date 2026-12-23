---
id: f413-01-spend-asks-once
milestone: f413-clean-ups-from-reviews
area: factory
difficulty: 1
refactor: true
depends_on: []
files:
  - factory_dashboard/sheet.py
tests:
  - tests/factory_dashboard/test_sheet.py
---

### Goal
`_milestone_spend` asks the database once for a milestone's dollars by role, and returns what it returns today.

### Context
- `factory_dashboard/sheet.py`, `def _milestone_spend` (line 266). Its first query groups the jobs by role, so a developer job always gives a `developer` row, whose empty sum is read as 0. The second query (`dev_rows`) and the branch that uses it can never add anything.
- `tests/factory_dashboard/test_sheet.py`, the `test_spend_…` tests (line 1487 on): `test_spend_developer_with_jobs_no_dollars` already guards the $0 developer row. They need no change.

### Done when
- `_milestone_spend` runs one query: `dev_rows`, its branch, `seen_roles` and their comments are gone
- a milestone with a developer job and no developer dollars still lists "Developers, on your GPU" at $0
- the order, the shares and the empty list when nothing cost anything are unchanged
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 421
gate_failures: []
tokens: 213096
```
