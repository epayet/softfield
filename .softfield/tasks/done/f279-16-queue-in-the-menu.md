---
id: f279-16-queue-in-the-menu
milestone: f279-i-would-like-to-be-able
difficulty: 3
depends_on: []
files:
  - factory_dashboard/templates/base.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_app.py
---

### Goal
The menu has a Queue page: first in More on a phone, and first after Board's seam on a wide screen, as the Proposed side of the mock-up draws it.

### Context
Read `.softfield/cards/f279-i-would-like-to-be-able.md` (D14) and the menu pictures in `.softfield/cards/f279-mockup/queue-fixes.html`.
- `more_pages` in `factory_dashboard/templates/base.html` lists the seven pages after Board; add `("/queue", "Queue", "every project's jobs and tickets, in the order the runner takes them")` first, so every other page's `data-i` moves up by one.
- `factory_dashboard/static/dashboard.css` (F281, the rules after `nav.tabs.slots > .seam`) gives each `a.also[data-i]` a width and one breakpoint per page, by the formula in its comment (362 + 14 + the pages shown + 130 + 32 px). Redo them for eight: Queue about 86 px, the others keep their widths under their new index; the breakpoints come out near 650, 740, 840, 910, 990 and 1100 px, and from about 1150 px all eight fit and More goes. Check them on a real width with the browser tests, as F281's do.
- `/queue` is the page's `active` path, so More names and lights it there, as it does for the others.

### Done when
- on a phone, More lists Queue first, and on `/queue` the fourth slot reads "Queue"
- from about 650 px Queue is the first page after the seam; each step puts one more page in the row, none wraps, and from about 1150 px all eight show and More is gone
- every other page's link and place reads as before, one step later
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2293
gate_failures: []
tokens: 4585973
```
