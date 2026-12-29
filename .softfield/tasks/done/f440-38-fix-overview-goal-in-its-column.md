---
id: f440-38-fix-overview-goal-in-its-column
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
depends_on: []
files:
- factory_dashboard/static/dashboard.css
- factory_dashboard/templates/_partials/queue.html
tests:
- tests/factory_dashboard/test_overview.py
finding: f440-let-s-find-opportunities-to-reduce-goal-column
---

### Goal
On the Overview's queue, draw a ticket's goal under its first line at the row's full text width, and never print "NONE" for an early ticket with no card.

### Context
- `.belt li` in `factory_dashboard/static/dashboard.css` is a grid of `28px 1fr`. A ticket row in `factory_dashboard/templates/_partials/queue.html` has three children (`.n`, `.row-header`, `.goal`), and nothing places `.goal`, so it falls on row 2 in the 28px number column and is cut after a few characters.
- A bug ticket has no card (`card` is None in the stored plan). When one runs early, the row's first line ends "· NONE".
- A test reading the CSS as text can't see either. Draw the page: `test_needs_you_rows_have_lines_under_them` in `tests/factory_dashboard/test_overview.py` shows how to serve `/` to `page` at `PHONE` width.

### Done when
- at 390 px, with a 300-character goal, the goal's box starts where the first line starts and is as wide as it (measured in the browser), stays one line and ends in an ellipsis
- the same holds on the row at work
- a row with a 300-character goal and one with a 60-character goal are equally high
- an early bug ticket (`card=None`, `early_for` set) says "early: … waits for it" and its first line has no "NONE"
- an early ticket with a card still shows the card's name
- the listed `tests:` pass, and fail without the change
- all gates pass

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1612
gate_failures: []
tokens: 2414835
```
