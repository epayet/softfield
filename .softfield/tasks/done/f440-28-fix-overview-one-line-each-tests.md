---
id: f440-28-fix-overview-one-line-each-tests
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
depends_on: [f440-39-next-in-line-tests-move]
files:
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_overview_page.py
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_overview_page.py
finding: f440-let-s-find-opportunities-to-reduce-C4973-4
---

### Goal
On the Overview's Next in line, a ticket's goal starts under its name, not under its number, and tests that measure the drawn page hold it there.

### Context
The picture is Proposed under "/ (Next in line and the week)" in `.softfield/cards/f440-mockup/say-it-once.html`: its `.clip` line is the goal.
- **The flaw:** in `factory_dashboard/static/dashboard.css`, `.belt li` is a grid of two columns, the number and the text. `.belt .goal` has `grid-column: 1 / -1`, so the goal starts in the number's column. The older `.goal` rule also caps it at `60ch`.
- **The tests missed it.** They are at the end of `tests/factory_dashboard/test_overview_page.py`: `test_goal_spans_full_width_at_phone` and `test_goal_on_row_at_work` never measure where the goal starts or its width, `test_goal_rows_are_equal_height` opens no browser and compares no height, and `test_the_overview_queue_goal_stays_one_line_even_when_at_work` reads the CSS as text.
- **Rework these four, don't add beside them.** Measure with Playwright's `bounding_box()`, the goal against the row's `.row-header`.
- **Less code:** the goal tests and the two early-ticket tests after them each copy an app, a client and a route. Use the `serve` fixture and `open_page` from `tests/factory_dashboard/conftest.py` instead; `serve(live=False)` has no job at work.
- `test_a_running_job_with_no_tokens_says_no_tokens_reported_yet` stays in `tests/factory_dashboard/test_overview.py`. The readout is in `factory_dashboard/templates/_partials/running.html`.

### Done when
- at 390 px and at 1200 px wide, with a 300-character goal, the goal's box has the same left edge and the same width as the row's first line, within 1 px
- the same holds on the row at work
- that goal is one line and cut: its `scrollWidth` is more than its `clientWidth`, and its `text-overflow` is `ellipsis`
- a row with a 300-character goal and one with a 60-character goal have the same measured height at 390 px, with first lines of the same length
- at 390 px the page doesn't scroll sideways
- the goal's `title` is the whole 300 characters
- a ticket with no goal has no `.goal` in its row
- the job with no tokens shows a dash and "Read · 3 turns" in one readout
- no test in `tests/factory_dashboard/test_overview_page.py` calls `create_app(` itself
- the listed `tests:` pass, and the left-edge test fails without the change to the style sheet
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: blocked
reason: tests/factory_dashboard/test_overview.py: 4038 lines, over the limit of 4000; it needs a planned split
```

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 402
gate_failures: []
tokens: 7156
```
