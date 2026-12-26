---
id: f444-02-one-listener-marks-the-review
milestone: f444-clean-ups-from-reviews-11
area: factory
difficulty: 3
refactor: true
depends_on: []
files:
  - factory_dashboard/templates/proposal.html
tests:
  - tests/factory_dashboard/test_proposal.py
  - tests/factory_dashboard/test_thread_proposals.py
---

### Goal
On a proposal's review page, one listener marks the review box as on its way for every button that sends a request, in place of the same line on nine buttons.

### Context
D2 in `.softfield/cards/f444-clean-ups-from-reviews-11.md`. All the code is in `factory_dashboard/templates/proposal.html`.
- The nine buttons are those whose `hx-on::before-request` adds `on-its-way` to `#actions`: `send-back`, `accept-adr`, `approve-plan`, `approve-merge`, `plant`, `approve-first-button`, `reject-button`, `refresh-button`, `set-aside-button`.
- `refresh-button` and `set-aside-button` also disable themselves there: they keep `hx-on::before-request="this.disabled = true"`. The other seven lose the attribute.
- Put the listener in the page's last inline script, after its `if (!sendBack) return`. It listens for `htmx:before-request` and acts when `event.detail.elt` is a button with `hx-post="/requests"`.
- **Listen on the `.dock-host` element, not on the document.** `factory_dashboard/templates/base.html` listens on the document and leaves alone a button that is already hidden: this listener must run before it. Not on each button either: a poll redraws `#approval`.
- The Add a note form and the polls send from the dock too. They are not buttons, and must not mark the box.
- For the new test, follow `test_pressing_approve_first_posts_it_and_shows_on_its_way` in `tests/factory_dashboard/test_proposal.py`.

### Done when
- the template adds `on-its-way` from script in one place only
- pressing any of the nine shows the dashed "On its way" box at once, hides the buttons and sends one request, as today
- a new browser test presses Accept ADR, Plant it and Reject, which no test presses today, and finds the box on its way each time (it passes on main too)
- existing tests keep their assertions
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
