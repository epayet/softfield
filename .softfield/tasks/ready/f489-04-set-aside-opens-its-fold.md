---
id: f489-04-set-aside-opens-its-fold
milestone: f489-runs-draws-all-1-457-runs
difficulty: 5
depends_on: [f489-03-tickets-latest-200]
files:
  - factory_dashboard/templates/_partials/page_plate.html
  - factory_dashboard/templates/tickets.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_tickets.py
---

### Goal
Pressing "set aside" on the Tickets plate opens the set-aside fold and brings it into view.

### Context
The picture to build is Proposed under "Tickets" in `.softfield/cards/f489-mockup/latest-200.html`. Read D4 and D5 in `.softfield/cards/f489-runs-draws-all-1-457-runs.md`.
- In `factory_dashboard/templates/_partials/page_plate.html` a number may have a third value, an address: that one is drawn as an `<a>` in place of its `<div>`, with the same `<b>` and `<span>`. Nine other pages use the macro with pairs: their HTML doesn't change. Update the comment at its top.
- In `factory_dashboard/static/dashboard.css` the count's look is under `.page-plate > div`, three rules and their phone versions: the link takes the same ones. Its words are in the link colour, `var(--accent)`, with "↓" after them as the mock-up draws it.
- The address is `#later`, the fold's id in `factory_dashboard/templates/tickets.html`. A browser scrolls to a closed `<details>` and leaves it closed, so a short script at the end of that template opens it: when the page loads with `#later`, and on each press of the link. **Pressing the same link twice fires no `hashchange`, so listen to the press itself.** Keep the script in a function.
- The top bar is sticky and covers what an address scrolls to: give the fold a `scroll-margin-top` as `.report-graphs .panel` has.
- For the browser tests use `open_page` from `tests/factory_dashboard/conftest.py`, as `test_remove_fold_asks_once_then_shows_removing_at_once` does, with the `later_client` fixture. Add enough tickets that the fold starts below the window.

### Done when
- in a browser 390 px wide, pressing "set aside" on the plate opens the fold, and its heading is inside the window and below the top bar
- after closing the fold by hand and scrolling up, a second press opens it again
- opening `/tickets#later` shows the fold open, and plain `/tickets` shows it closed
- at 390 px the plate is at most 72 px high and the page has no sideways scroll
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
