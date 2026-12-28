---
id: f440-21-fix-tickets-list-first
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
depends_on: []
files:
- factory_dashboard/tickets.py
tests:
- tests/factory_dashboard/test_tickets.py
- tests/factory_dashboard/test_jobs.py
finding: f440-let-s-find-opportunities-to-reduce-C4965-1
---

### Goal
Fix a checkpoint finding on f440-07-tickets-list-first: Ticket card filtering and display do not consistently implement the ticket plate rules

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f440-07-tickets-list-first.md`. What it found is under Finding:
- f440-let-s-find-opportunities-to-reduce-C4965-1, blocking: in `factory_dashboard/tickets.py`, line 211.

### Finding
f440-let-s-find-opportunities-to-reduce-C4965-1: Ticket card filtering and display do not consistently implement the ticket plate rules
> In list_later_tickets, milestone filtering uses only exact m.key = ?, unlike list_tickets, so a short key such as F314 cannot filter set-aside rows. The Card data also retains long keys, while Done requires the short key and “bug” for bug rows. ticket_states(conn) lists states globally instead of only for the project's tickets. The template is also wrong: “Diff” is used instead of “Difficulty,” and bug rows/cards are rendered as “–” or the ticket kind instead of “bug.” Ticket Goal: “A project's own page is drawn in panels like the rest” is unrelated; correct quote: “the Card box takes the short key as well as the long one” and “a bug's row says 'bug'.”

### Done when
- what each finding describes no longer holds, and a test shows it
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1272
gate_failures: []
tokens: 2690753
```
