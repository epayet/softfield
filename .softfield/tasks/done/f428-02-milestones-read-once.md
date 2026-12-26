---
id: f428-02-milestones-read-once
milestone: f428-clean-ups-from-reviews-5
area: factory
difficulty: 2
refactor: true
depends_on: []
files:
  - factory_dashboard/milestones.py
tests:
  - tests/factory_dashboard/test_milestones.py
---

### Goal
`milestone_rows` reads the project's milestones once and uses those rows, instead of reading them twice and copying them into two dictionaries.

### Context
Decision D2 in `.softfield/cards/f428-clean-ups-from-reviews-5.md`. All in `def milestone_rows` in `factory_dashboard/milestones.py`.
- One query gives `id`, `key`, `title`, `status`, `started`, `ended` and `state`. Keep its rows in one dictionary by key; it replaces `milestone_meta`, `meta`, `milestone_ids` and `no_data`.
- The second query's `ORDER BY m.key` isn't needed: each of the three final sorts ends on the key.
- **A milestone in `trends` may have no row in the dictionary: today its status and dates are then None, and that stays.**
- Leave the rest of the function as it is: the three groups, their sorts and the jobs and tickets queries.

### Done when
- `milestone_rows` has one query on the `milestones` table, and no dictionary that copies a row's columns
- the list shows the same milestones, in the same order, with the same cells
- a milestone with no state, no end date and no tickets, not done, is still left out
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 955
gate_failures: []
tokens: 1134745
```
