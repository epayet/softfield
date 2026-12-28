---
id: f440-35-fix-tickets-card-column
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 3
depends_on: []
files:
  - factory_dashboard/tickets.py
  - factory_dashboard/templates/tickets.html
tests:
  - tests/factory_dashboard/test_tickets.py
finding: f440-let-s-find-opportunities-to-reduce-C4965-1
agent: lead
---

### Goal
The Tickets list's Card column names a card by its short key, and says "bug" on a bug's row.

### Context
A checkpoint on `.softfield/tasks/done/f440-21-fix-tickets-list-first.md` found the Card column unchanged in `factory_dashboard/templates/tickets.html`: it still prints the long key (`f314-if-copilot-has-pacing-logic-it`) and "–" for a bug.
- The picture is Proposed under "/tickets" in `.softfield/cards/f440-mockup/say-it-once.html`: the cell reads F314.
- `short_key` is already imported in `factory_dashboard/tickets.py`.
- f440-21 put "bug" in the Kind column instead, in both tables. The "bug" belongs in the Card column; the Kind column goes back to `t.kind or "–"`, and `t.kind or "developer"` in the set-aside table.
- `test_bug_rows_show_bug_not_dash` can't fail: the ticket's own id holds "bug". Read the cells of its row instead.

### Done when
- a ticket of card `f314-if-copilot-has-pacing-logic-it` has a Card cell that reads exactly "F314", linking to the same filtered list as today
- a bug's Card cell reads exactly "bug", and its Kind cell shows its kind, or "–" when it has none
- a ticket with no card still shows "–"
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
