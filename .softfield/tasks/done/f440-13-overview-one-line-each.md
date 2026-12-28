---
id: f440-13-overview-one-line-each
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
depends_on: []
files:
  - factory_dashboard/templates/_partials/queue.html
  - factory_dashboard/templates/_partials/running.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_overview.py
---

### Goal
On the Overview, a Next in line row is who and which card, then its goal cut to one line.

### Context
The picture to build is Proposed under "/ (Next in line and the week)" in `.softfield/cards/f440-mockup/say-it-once.html`: its `.clip` line is the goal.
- `factory_dashboard/templates/_partials/queue.html` prints each ticket's whole goal in the middle of the row. The belt's styles are `.belt` in `factory_dashboard/static/dashboard.css`.
- In `factory_dashboard/templates/_partials/running.html`, a job with no tokens yet has the readout "no tokens reported yet".
- Several tests in `tests/factory_dashboard/test_overview.py` read a row's words in order (after "Next in line"): change the order, keep every word.

### Done when
- a ticket's row has its id, who does it, what it waits for or why it is early, its card and its project on the first line, and its goal on a second
- the goal is one line, cut with an ellipsis, with the whole goal as its hover title; a ticket with no goal has no second line
- the row being worked on keeps its light and its words
- at 390 px wide no row makes the page scroll sideways, and a goal of 300 characters gives the same row height as one of 60, measured in a browser
- a running job with no tokens yet shows a dash over "Read · 0 turns"
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1571
gate_failures: []
tokens: 3216979
```
