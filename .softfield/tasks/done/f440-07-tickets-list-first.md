---
id: f440-07-tickets-list-first
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
depends_on: [f440-02-page-plate-on-runs]
files:
  - factory_dashboard/tickets.py
  - factory_dashboard/templates/tickets.html
  - factory_dashboard/templates/jobs.html
  - factory_dashboard/templates/_partials/pick.html
tests:
  - tests/factory_dashboard/test_tickets.py
  - tests/factory_dashboard/test_jobs.py
---

### Goal
The Tickets page opens on the list of tickets, with those set aside in a closed fold under it.

### Context
The picture to build is Proposed under "/tickets" in `.softfield/cards/f440-mockup/say-it-once.html`. Read D1 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- In `factory_dashboard/templates/tickets.html` the Set aside section is a panel inside the Tickets panel, above the list. Its rows, their Queue buttons and their `answer-` boxes move as they are.
- The fold is a `<details class="panel details-section">`, as Archived in `factory_dashboard/templates/planning.html`. Keep the id `later`.
- `short_key` is already imported in `factory_dashboard/tickets.py`.
- The Jobs page has the same select list, the `pick` macro at the top of `factory_dashboard/templates/jobs.html`. Both pages use one macro: move it to `factory_dashboard/templates/_partials/pick.html` and import it in both, never a copy.
- `def list_jobs` in `factory_dashboard/jobs.py` has the condition that takes a short or a long key. In `factory_dashboard/tickets.py` the list and the set-aside rows each filter by `m.key = ?`: both take the short key.

### Done when
- the page plate opens the page, with the number of tickets set aside when there are any
- the filters and the list come first; Set aside · N is a closed fold after them, with every row and button it has today; with none set aside there is no fold
- pressing Queue in the opened fold still shows the answer in that row
- the Card column shows the short key (F314), linking to the same filtered list as today; a bug's row says "bug"
- State is a select list of the states the project's tickets have, "any" first and the chosen one selected; the Card box takes the short key as well as the long one
- the headings are Ticket, Card, Kind, Difficulty, State, Attempts, Last worked, Merged by, Lines
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2690
gate_failures: []
tokens: 3992720
```
