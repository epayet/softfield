---
id: f412-01-menu-order
milestone: f412-reorder-the-menu-i-want-queue
difficulty: 2
depends_on: []
files:
  - factory_dashboard/templates/base.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_memory.py
---

### Goal
After Overview, Planning and Board, the menu lists its ten pages in the owner's order: Queue, History, Projects, Memory, Reports, Jobs, Runs, Agents, Bench, Tickets.

### Context
Read the Decisions in `.softfield/cards/f412-reorder-the-menu-i-want-queue.md`; the picture to build is Proposed in `.softfield/cards/f412-mockup/menu-order.html` (its dashed green outlines only mark what moved).
- `more_pages` in `factory_dashboard/templates/base.html` is the one list; the row and More's plate both draw it. Reorder its entries, each keeping its path, label and words.
- `factory_dashboard/static/dashboard.css` gives widths and breakpoints by index (`a.also[data-i="…"]` and the `min-width` steps after it), so they must follow the pages. Widths for 1 to 10: 86, 110, 110, 100, 100, 76, 76, 96, 86, 100 px. Steps for 1 to 8: 650, 740, 850, 950, 1050, 1120, 1200, 1300 px; 9 and 10 stay together at 1350 px.
- In `tests/factory_dashboard/test_app.py`, the old order is in `TABS`, `SEVEN`, the two tests that list the ten links and their words by position, the full-width test's widths, the list of steps, and the cases that say which page is in the row at a width (History at 900 px and Memory at 1200 px are now in the row). Update their docstrings and comments too.
- `tests/factory_dashboard/test_memory.py` expects Memory last in More with index 10; it is now fourth.

### Done when
- the row and More's plate both list Queue, History, Projects, Memory, Reports, Jobs, Runs, Agents, Bench, Tickets, each with the link and words it has today
- at 1350 px all ten show at the widths above and More is gone; at 900 px the row ends Projects and More holds the other seven
- at each step's width, and 1 px below it, nothing in the bar is cut or reaches past the window
- on a page that is in the row its own slot is lit and More reads "More"; on one held in More, More is lit and names it
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 251
gate_failures: ['task-tests', 'stopped']
tokens: 3538
```
