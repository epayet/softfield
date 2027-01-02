---
id: f440-39-fix-overview-goal-starts-at-the-text
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
depends_on: []
files:
- factory_dashboard/static/dashboard.css
- tests/factory_dashboard/test_overview.py
tests:
- tests/factory_dashboard/test_overview.py
finding: f440-let-s-find-opportunities-to-reduce-goal-start
---

### Goal
On the Overview's queue, start a ticket's goal where its first line starts, not under the row's number, and make the goal's tests measure what the browser draws.

### Context
- `.belt .goal` in `factory_dashboard/static/dashboard.css` spans both grid columns (`28px 1fr`), so the goal starts under the number, against the row's coloured edge, left of the first line.
- The tests f440-38 added at the end of `tests/factory_dashboard/test_overview.py` never measure a position, width or height: `test_goal_rows_are_equal_height` only looks for `class="goal"`. Replace them, and `test_the_overview_queue_goal_stays_one_line_even_when_at_work` (it reads the CSS as text), with fewer, shorter tests.
- `open_overview` in the same file already serves `/` to `page`: use it, with one helper that stores the plan, instead of a copy per test. The viewport is `PHONE` from `tests/layout.py`.
- The file is 3962 lines and the limit is 4000, so it must end shorter than it is now.

### Done when
- at 390 px, with a 300-character goal, the goal's left and right edges are those of the row's `.row-header` (both read with `bounding_box()`), on a waiting row and on the row at work
- the goal is one line, its `scrollWidth` is greater than its `clientWidth`, its `text-overflow` is `ellipsis` and its `title` is the whole goal
- a row with a 300-character goal and one with a 60-character goal are equally high (measured)
- a ticket with no goal draws no second line, and the page does not scroll sideways
- an early ticket with no card has no "NONE" in its row; one with a card shows the card's name in its row (read the row's text, not the whole page)
- `tests/factory_dashboard/test_overview.py` ends under 3850 lines, with no other test removed
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 559
gate_failures: ['task-tests', 'task-tests']
tokens: 10155
```
