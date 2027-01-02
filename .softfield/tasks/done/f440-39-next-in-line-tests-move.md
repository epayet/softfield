---
id: f440-39-next-in-line-tests-move
agent: lead
tests_only: true
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 3
max_diff: 3000                      # a move counts its lines twice: removed and added
depends_on: []
commands: [cp, sed -i]
files:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_overview_page.py
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_overview_page.py
---

### Goal
The tests of the Overview's Next in line move from `tests/factory_dashboard/test_overview.py`, 38 lines from its 4,000-line limit, to `tests/factory_dashboard/test_overview_page.py`; no test changes.

### Context
A move only, as ADR 55 item 6 asks (`.softfield/adr/55-a-file-at-its-size-limit-is-split-by-plan.md`). `factory_dashboard/overview_page.py` draws the panel, and its test file has 132 lines.
- **To move, in this order:**
  - `_ListItems` and `test_next_in_line_li_sits_directly_in_ol_and_no_empty_n_spans`
  - from `test_no_plan_shows_its_message_once` to `test_overview_queue_panel_says_no_plan_yet_when_none_is_stored`
  - from `test_next_in_line_lights_its_row_when_a_job_runs` to `test_next_in_line_has_no_tag_when_nothing_runs`
  - from `test_the_overview_queue_goal_stays_one_line_even_when_at_work` to the end of the file
- **Staying:** `write_queue`, `queue_client`, `test_the_overview_shows_no_priority_number` (f463-01 names it there), the `test_live_queue_…` tests, and every helper another file imports (`_plan`, `section`, `section_raw`, `STATIC`).
- The new home imports the helpers it needs from `tests/factory_dashboard/test_overview.py`, as it does already. Never the other way round: that would be a circle.
- The copied browser set-up inside the goal tests moves as it is: f440-28 replaces it next.

### Done when
- each test named above is in `tests/factory_dashboard/test_overview_page.py`, none renamed or edited beyond imports
- the two files together hold the same number of tests before and after
- `tests/factory_dashboard/test_overview.py` is at most 3,100 lines
- imports nothing uses any more are gone from it
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
