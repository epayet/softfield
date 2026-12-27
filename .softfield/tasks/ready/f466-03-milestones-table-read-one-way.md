---
id: f466-03-milestones-table-read-one-way
milestone: f466-clean-ups-from-reviews-15
difficulty: 2
tests_only: true
depends_on: []
files:
  - tests/factory_dashboard/test_milestones.py
tests:
  - tests/factory_dashboard/test_milestones.py
---

### Goal
The Milestones page's tests cut its table into rows and cells in one place.

### Context
D3 in `.softfield/cards/f466-clean-ups-from-reviews-15.md`. `def _row_cells` in `tests/factory_dashboard/test_milestones.py` gives a row's cells as text, and the row's HTML, for an exact key; it fails by itself when the row isn't there. Search the file for `<tr>`: each other match is a test cutting the table by hand.
- **One helper cuts the table** into its rows, each with its cells as text and its HTML. `_row_cells` picks a row from it, and a new `_keys(html)` returns the first cell of every row, in the page's order. Put the three above the first test.
- **Tests of the order** call `_keys`: `test_milestones_groups_and_sorts_correctly`, `test_done_milestones_newest_first`, `test_not_started_ordered_by_priority`, `test_not_started_follow_the_list_not_their_key`.
- **Tests of one row** call `_row_cells`: `test_milestone_with_no_tickets_shows_dashes`, `test_milestone_numbers_match_queries`, `test_milestone_f1_cells`, `test_milestone_f2_cells`, `test_a_built_milestone_row_shows_the_planted_to_build_tag`, `test_a_non_built_milestone_row_has_no_planted_to_build_tag`.
- **The tag's test** still checks three things: `class="card-built"` is in F1's and F2's rows, their title cell's text starts with "planted to build" (F2's goes on with "The factory reviews itself"), and F10's row has no such class.
- **The test of rows not built** looks for "F1" anywhere in the key today, so it reads F10's row too: check both keys.
- Leave `test_cards_not_started_follow_the_queue_s_list`: it reads the links, not the cells.

### Done when
- `<tr>` is searched for in one function of `tests/factory_dashboard/test_milestones.py`
- every test is still there, and each checks at least what it checked before
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)
