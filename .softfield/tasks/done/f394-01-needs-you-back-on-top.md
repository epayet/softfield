---
id: f394-01-needs-you-back-on-top
milestone: f394-needs-you-should-probably-be-at
difficulty: 2
depends_on: []
files:
  - factory_dashboard/templates/overview.html
  - factory_dashboard/templates/_partials/needs_you.html
  - factory_dashboard/templates/_partials/live.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_overview.py
---

### Goal
On the Overview, Needs you is the first panel again, in its full hazard-yellow frame, and leaves no trace when nothing waits.

### Context
Read `.softfield/cards/f394-needs-you-should-probably-be-at.md` (D1–D3) and build the Proposed side of `.softfield/cards/f394-mockup/overview.html`.
- `factory_dashboard/templates/overview.html`: the `#live-needs-you` div at the end of the page is the Overview's single poller (it polls `/live`, selects `#needs-you` and `#live-facts` into itself, and swaps `#now`, `#queue`, `#allowance` out of band). Move that div, as it is, to the top of `.page`, before the Now and Queue row; keep its ids and attributes, since `factory_dashboard/static/notify.js` and the top bar's Planning count read what it polls. Update its comment (it says "At the bottom of the page (F97)").
- `factory_dashboard/templates/_partials/needs_you.html`: drop the `calm` class from `#needs-you`, so it draws as `.panel.needs` (hazard border and header). Update the comment at the top ("Drawn at the bottom of the Overview"); `factory_dashboard/templates/_partials/live.html`'s first comment says the same order and gets the same fix.
- `factory_dashboard/static/dashboard.css`: remove the `.panel.needs.calm` rule and its F97 comment (nothing else uses it). When the poller holds no `#needs-you`, it must not add a gap in `.page`'s grid (for example hide `#live-needs-you` when it has no `#needs-you` inside, with `:has()`); `#live-facts` keeps working either way.
- `tests/factory_dashboard/test_overview.py`, `test_the_overview_shows_every_panel_in_order`: the expected order becomes `needs-you` first, then the rest as today.

### Done when
- with something on a desk, the Overview's sections are in the order `needs-you`, `now`, `queue`, `allowance`, `line-live`, `away`
- `#needs-you` has the classes `panel needs` and not `calm`
- with nothing on any desk and no other need, the page has no `#needs-you` and its first section is `now`, with no empty grid gap above it
- `/live` still returns `#needs-you`, `#live-facts` and the out-of-band parts as before, and its `data-notices` are unchanged for the same data
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 625
gate_failures: []
tokens: 498976
```
