---
id: f440-22-fix-tickets-list-first-tests
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
depends_on: [f440-35-fix-tickets-card-column]
files:
- tests/factory_dashboard/test_tickets.py
tests:
- tests/factory_dashboard/test_tickets.py
- tests/factory_dashboard/test_jobs.py
finding: f440-let-s-find-opportunities-to-reduce-C4965-2
tests_only: true
---

### Goal
Fix a checkpoint finding on f440-07-tickets-list-first's tests: Ticket tests check labels and presence instead of exact merged plate content

### Context
By copilot-auto, standing in for the lead at a checkpoint, on the merge of `.softfield/tasks/done/f440-07-tickets-list-first.md`. It found the code right and its tests weak: change only tests. They pass on main's code, as they should. What it found is under Finding:
- f440-let-s-find-opportunities-to-reduce-C4965-2, should-fix: in `tests/factory_dashboard/test_tickets.py`, line 1391.

### Finding
f440-let-s-find-opportunities-to-reduce-C4965-2: Ticket tests check labels and presence instead of exact merged plate content
> test_the_tickets_page_has_card_column_with_milestone_links only checks that "f1" and an f1 link appear somewhere in the HTML, not that the Card cell is F1 rather than f1-long-key, links to the exact filtered URL, or renders a bug row as "bug." test_the_tickets_page_has_state_as_select only checks presence and a selected done option; it does not prove options come from the selected project's tickets or that "any" is ordered first and chosen state remains selected. No test checks the exact main-table headings (Ticket, Card, Kind, Difficulty, State, Attempts, Last worked, Merged by, Lines), or short-key filtering for set-aside rows. test_filter_by_milestone_shows_only_matching also derives success from ticket IDs instead of checking Card and long/short filter behavior.

Also seen on the merge of `.softfield/tasks/done/f440-21-fix-tickets-list-first.md`, in the same file:
- `test_ticket_states_filters_by_project` writes no other project's ticket, so it passes with no project filter.
- `test_later_tickets_milestone_filter_matches_short_key` uses a card whose key is `m4`, short already, so the exact-key filter passes it. A long key such as `f314-if-copilot-has-pacing-logic-it` tells them apart.

### Done when
- each finding above no longer holds: the tests it names check content, and would fail if the code were wrong
- the listed `tests:` pass, with only tests changed
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1781
gate_failures: []
tokens: 4105453
```
