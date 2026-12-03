---
id: f123-03-projects-order-taken
milestone: f123-projects-page-drag-to-reorder
difficulty: 3
depends_on: []
files:
  - factory_dashboard/static/projects.js
tests:
  - tests/factory_dashboard/test_projects.py
finding: f123-projects-page-drag-to-reorder-F1
area: factory
---

### Goal
After "Send new order" on the Projects page, the "on its way" marks go by themselves once the runner takes the order, without a reload, as the card's Done when asks.

### Context
- `factory_dashboard/static/projects.js` keeps `sent` true after a send, and nothing ever asks the dashboard again, so every row reads "on its way · at the runner's next pick" until the owner reloads. Before F123 the send's answer polled its request and showed it done.
- The server already knows: `factory_dashboard/templates/projects.html` draws `#projects-order` with `data-asked="false"` once the runner has taken the `project_order`, and `setUp()` in `projects.js` reads it when a new section comes in.
- The worked example: the archive redraw at the foot of `factory_dashboard/templates/projects.html` (`htmx.ajax("GET", …, {target: "#projects-order", swap: "outerHTML", select: "#projects-order"})`), and the board's `follow` in `factory_dashboard/static/board.js`, which waits every 10 s and on coming back to the page, and does nothing while the owner is busy.
- While `sent` is true, every 10 s (and on `visibilitychange` back to the page) redraw `#projects-order` that way, only when nothing is moved (`#order-bar` hidden), no drag is held (`Order.dragging()`) and `#order-sheet` is not open. Stop once a redrawn section says `data-asked="false"`.
- Browser test example: `test_send_posts_the_whole_project_order_once_and_projects_show_it_on_its_way` in `tests/factory_dashboard/test_projects.py`; take the request as the runner does with `metrics.finish_request` (see `_runner_takes` there).

### Done when
- after a send, once the runner finishes the `project_order`, within 15 s no row has an "on its way" note or the dashed edge, and the order shown is the one sent
- while a project is moved and not sent, or the ⋯ menu is open, the section is not redrawn: the move and the bar stay
- with no order sent, the page asks for nothing
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1647
gate_failures: []
tokens: 1835622
```
