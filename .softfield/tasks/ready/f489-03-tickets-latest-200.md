---
id: f489-03-tickets-latest-200
milestone: f489-runs-draws-all-1-457-runs
difficulty: 4
depends_on: [f489-01-one-line-for-the-rest]
files:
  - factory_dashboard/tickets.py
  - factory_dashboard/templates/tickets.html
tests:
  - tests/factory_dashboard/test_tickets.py
---

### Goal
The Tickets page lists the 200 latest tickets, with a link to all of them.

### Context
The picture to build is Proposed under "Tickets" in `.softfield/cards/f489-mockup/latest-200.html`. Read D1 to D3 in `.softfield/cards/f489-runs-draws-all-1-457-runs.md`.
- The example to follow is the Jobs page as f489-01 left it: `def list_jobs` and `def jobs_page` in `factory_dashboard/jobs.py`, and the `latest_line` macro in `factory_dashboard/templates/jobs.html`. Use the same macro and the same `LATEST` from `factory_dashboard/queries.py`.
- `def list_tickets` in `factory_dashboard/tickets.py` keeps its order (latest worked first, those never worked on last) and its filters, and gets a count and a `LIMIT`. The filters apply before the cut.
- `ticket_count`, which the plate shows when nothing is set aside, is today the length of the list: it becomes the count, or the plate would say 200.
- The line goes right under the table, above the Set aside fold. `def list_later_tickets` stays as it is: the fold lists every set-aside ticket.

### Done when
- with 205 tickets and none set aside, `/tickets` lists 200 and the line reads "the 200 latest of 205 · show all ›", while the plate says 205
- with a state chosen that only a ticket past the 200th has, the page lists that ticket
- with a state and a card chosen and more than 200 matches, the "show all" link keeps both and lists every match, with no such line on that page
- with 200 tickets or fewer there is no such line
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
