---
id: f324-04-light-bar-poll
milestone: f324-the-planning-page-for-softfield-is
agent: lead
difficulty: 4
depends_on: [f324-03-requests-read-once]
commands: [softfield look]
files:
  - factory_dashboard/overview.py
  - factory_dashboard/templates/base.html
  - factory_dashboard/templates/_partials/live.html
  - factory_dashboard/templates/_partials/live_bar.html
  - tests/factory_dashboard/test_overview.py
  - .softfield/cards/f324-the-planning-page-for-softfield-is.md
tests:
  - tests/factory_dashboard/test_overview.py
---

### Goal
The poll every page runs every 5 seconds builds only the top bar's facts and the phone notices, not the Overview's whole live part, and the card records the times after.

### Context
Read `.softfield/cards/f324-the-planning-page-for-softfield-is.md` ("What happens today", "Measured before", D7).
- Today `base.html`'s `#live-poll` fetches `/live` (`live` and `_live_context` in `factory_dashboard/overview.py`) and keeps only `#live-facts` (`data-notices`, `data-all-done`, read by `factory_dashboard/static/notify.js`), plus the out-of-band Planning tab and `factory_dashboard/templates/_partials/bar_status.html` (all in `factory_dashboard/templates/_partials/live.html`). `/live` builds every project's board, the floor, Now and the queue for that.
- Add `GET /live/bar`, drawing a new template, `factory_dashboard/templates/_partials/live_bar.html`, with those three parts only, built from `top_bar` (`factory_dashboard/app.py`) and the notices and all-done that `_live_context` builds today. Move the notices' and all-done's building into a function both routes call, so they can't drift. Build no board and no Now or queue for it, unless the notices truly need one: then say which in the card.
- `base.html`'s `#live-poll` asks `/live/bar`. The Overview's own poll (`#live-needs-you` in `factory_dashboard/templates/overview.html`) keeps `/live`. Check what else selects `#live-facts` or the Planning tab from `/live`; remove them from `factory_dashboard/templates/_partials/live.html` if nothing does, or say in the card why they stay.
- Test first: on the same fixture (two projects, an open item, an open proposal) `/live/bar` gives the same notices, all-done, Planning count and status as `/live`, and builds no board (patch `board` to count).
- Then measure as f324-01 did, the same eight addresses plus `/live/bar?project=softfield`, and write a `## Measured after` section beside "Measured before". If softfield's Planning or Board page still takes over 1 s, say what takes the time and propose a fix in the card: don't widen this ticket.

### Done when
- every page except the Overview polls `/live/bar`, which builds no board, and its notices, all-done, Planning count and status equal `/live`'s on the same data
- phone notifications and the top bar behave as before (the existing notify and top-bar tests pass unchanged)
- the card has its `## Measured after` section with the nine figures
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
