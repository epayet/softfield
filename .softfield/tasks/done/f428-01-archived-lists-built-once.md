---
id: f428-01-archived-lists-built-once
milestone: f428-clean-ups-from-reviews-5
area: factory
difficulty: 2
refactor: true
depends_on: []
files:
  - factory_dashboard/planning.py
tests:
  - tests/factory_dashboard/test_planning.py
---

### Goal
The Planning page builds its archived threads once and splits them into "Archived" and "Set aside", instead of building the whole list twice.

### Context
Decision D1 in `.softfield/cards/f428-clean-ups-from-reviews-5.md`. All in `factory_dashboard/planning.py`, a long file: go to the places by name.
- `_archived_threads`, `archived` and `set_aside` become one function, `archived_lists(conn, project, now) -> tuple[list[DeskItem], list[DeskItem]]`: the archived threads, then those set aside. One loop over the rows puts each thread in its list; a project not found gives two empty lists.
- `planning`, the page's route, is the only caller. It still passes `archived` and `set_aside` to the template, which doesn't change.
- `_put_aside` is then called once, so its `requests` argument goes and it calls `read_asked` itself. The route's `project_id` and `requests` lines go too, as nothing else there uses them.
- Keep in the new docstring what the two old ones say: most recently archived first, what "set aside" means (F73 D1), and that a message from the owner opens a thread again.
- The tests that guard this are in `tests/factory_dashboard/test_planning.py`, from `test_the_archived_list_shows_the_most_recently_archived_first` to `test_a_set_aside_thread_is_on_no_desk_group_and_not_in_the_planning_count`. They read the page, so none needs a change.

### Done when
- `_archived_threads`, `archived` and `set_aside` are gone from `factory_dashboard/planning.py`, and one page load calls `_put_aside` once
- the two lists keep their items, their order (the most recently archived first) and their words ("1 ADR, 1 plan · set aside 30 min ago", "archived 2 h ago")
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 556
gate_failures: []
tokens: 408026
```
