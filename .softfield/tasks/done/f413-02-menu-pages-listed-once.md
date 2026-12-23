---
id: f413-02-menu-pages-listed-once
milestone: f413-clean-ups-from-reviews
area: factory
difficulty: 2
tests_only: true
depends_on: []
files:
  - tests/factory_dashboard/test_app.py
tests:
  - tests/factory_dashboard/test_app.py
---

### Goal
The menu's ten pages are written once in `tests/factory_dashboard/test_app.py`, as one list of paths and names, and the other lists are built from it.

### Context
All in `tests/factory_dashboard/test_app.py`. The file is long: go to these places by line or name, don't read it whole.
- `TABS` (line 58): "/", "/planning", "/board", then the ten paths.
- `test_the_fourth_slot_names_a_sub_menu_page_and_lights_it` (its cases, line 124): the ten are the cases whose slot is not "More"; each has its own name as slot and its own path as `lit`.
- `test_the_sub_menu_lists_the_ten_pages_with_their_words` (line 157) and `test_the_row_draws_the_ten_from_the_sub_menu_s_list_with_their_words` (line 190): each compares with the same ten `("/queue?project=other", "Queue")` pairs.
- `TEN` (line 3689): the ten names.

The one list is `SUB_MENU`, (path, name) pairs in the menu's order (Queue, History, Projects, Memory, Reports, Jobs, Runs, Agents, Bench, Tickets), just above `TABS`. **Write it by hand; never read it from the app or its templates,** or the tests would no longer pin the menu.

### Done when
- `SUB_MENU` is the only place that lists the ten pages; `TABS`, `TEN`, the two tests' expected pairs and the ten cases of the fourth-slot test are built from it
- the fourth-slot test keeps its four "More" cases ("/", "/planning", "/board", "/milestones/f1") and still runs 14 cases
- `TABS` and `TEN` hold the same values in the same order as before
- no assertion is removed or made weaker, and no other test changes
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 496
gate_failures: []
tokens: 285197
```
