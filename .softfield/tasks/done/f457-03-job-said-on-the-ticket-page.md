---
id: f457-03-job-said-on-the-ticket-page
milestone: f457-when-a-lead-ticket-is-blocked
area: factory
difficulty: 3
depends_on: [f457-02-job-said-on-the-desk]
files:
  - factory_dashboard/templates/ticket.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_tickets.py
---

### Goal
A blocked ticket's page shows the job's last words in its Blocked panel, in the same plate as the desk.

### Context
Read D5 in `.softfield/cards/f457-when-a-lead-ticket-is-blocked.md`. The picture to build is the ticket's page in the Proposed half of `.softfield/cards/f457-mockup/job-said.html`.
- `factory_dashboard/templates/ticket.html` already gets `blocked`, the facts the desk reads; f457-02 gave them `said` (None when the job left no words).
- The plate goes in the `#blocked` panel, after the reason and before "It won't run again until you choose below." Reuse the `job-said` markup and CSS f457-02 added; add only the margin the panel needs.
- Follow the blocked ticket tests in `tests/factory_dashboard/test_tickets.py`. In them, the item's text is one line, then a newline and the job's words.

### Done when
- a ticket blocked with the words "I changed nothing: the page is gone." shows, in its Blocked panel, "The lead ticket changed nothing." with "The job said" and those words under it
- a bug ticket, which has no card, shows them too
- a blocked ticket with no words has no plate, and its panel looks as today
- at 390 px wide, a long word in the plate wraps and the page doesn't scroll sideways
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1528
gate_failures: []
tokens: 3370165
```
