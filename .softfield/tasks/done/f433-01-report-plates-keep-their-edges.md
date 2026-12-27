---
id: f433-01-report-plates-keep-their-edges
milestone: f433-on-a-weekly-report-an-idea
difficulty: 1
depends_on: []
files:
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/factory_dashboard/test_reports.py
---

### Goal
Let a weekly report's plates show the same edges as a review's: their area's colour at rest, dashed yellow on their way, yellow with the Fast lane switch on.

### Context
Read `.softfield/cards/f433-on-a-weekly-report-an-idea.md` (D1, D2).
- In `factory_dashboard/static/dashboard.css`, `.report-read .idea` comes after `.idea.on-its-way` and `.idea.lane-on` with the same weight, so its borders win. Cut it to `.report-read .idea { margin-bottom: 10px; max-width: 72ch; }` and delete the two rules under it, `.report-read .idea q` and `.report-read .idea.declined` (`.idea.declined` then does its job; `test_a_dropped_line_leaves_the_memory_page_and_is_grey_on_the_report` in `tests/factory_dashboard/test_memory.py` proves it). Leave `.report-read .short li` and every `.idea …` rule as they are.
- In `tests/factory_dashboard/test_reports.py`, add the new tests after `test_an_idea_on_its_way_shows_the_dashed_plate`. `_idea_client(tmp_path, plants=…)` makes the page's data, and `open_page(page, …, "/reports/2026-10-19")` opens it in the browser (the file's other `page` tests show how). The first idea's plate is `.report-read .idea.factory`; its switch is `[data-lane]`.
- To compare with a token's colour, read it in the page as `tests/factory_dashboard/test_thread.py` does for `--hazard`: a `p` with `color: var(--hazard)`, then its computed colour.

### Done when
- a new browser test: an idea on its way (a plant with result `None`) has computed `border-top-style` `dashed` and `border-top-color` equal to `--hazard`
- a new browser test: an idea at rest has a `border-left-width` of `4px` and a `border-left-color` equal to `--factory`; after a click on its Fast lane switch, `border-top-color` equals `--hazard` and `border-left-color` still equals `--factory`
- `.report-read .idea` in `dashboard.css` sets no border, background or padding, and `.report-read .idea q` and `.report-read .idea.declined` are gone
- the listed `tests:` pass, and the new tests fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2423
gate_failures: []
tokens: 5923306
```
