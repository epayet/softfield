---
id: f422-01-the-app-row-keeps-its-height
milestone: f422-there-is-some-layout-shifting-going
difficulty: 4
agent: lead
depends_on: []
files:
  - factory_dashboard/templates/_partials/app_row.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_projects.py
  - tests/factory_dashboard/test_stacks_routes.py
---

### Goal
An app's row on the Projects page keeps one height, its buttons their places, and stays inside its plate, through a Run and a Stop.

### Context
The picture to build is Proposed in `.softfield/cards/f422-mockup/app-row-steady.html`. Read "What I found", D1 to D5 and D7 in `.softfield/cards/f422-there-is-some-layout-shifting-going.md`.
- Measure first: write the browser test, see it fail on today's row, then change the row. Follow `test_run_opens_the_logs_box_and_the_build_shows_there_without_another_press` in `tests/factory_dashboard/test_projects.py` (its `_busy` helper, `page.route` for the press) and the `set_viewport_size` calls in `tests/factory_dashboard/test_base.py`.
- The row also grows sideways today: `.proj .plate` and the Archived bay's `.crate` are grids, and `.app-row` keeps its automatic minimum width, so the uncut `.lastline` stretches it past its plate. Measure this too before the fix, with a build line of 60 characters or more at 390 px.
- `.app-acts` is also used by the "No stack yet" row in `factory_dashboard/templates/projects.html`: leave that row as it is; the three buttons get their own `.app-keys`.
- The switched-off look is already there: `.btn:disabled` in `factory_dashboard/static/dashboard.css`. A switched-off button carries no `hx-post`, which existing tests check.
- The row's poll has no `hx-indicator`, so htmx sets `htmx-request` on the row itself. Correct the comment that says otherwise in `test_a_busy_row_says_what_it_is_doing_with_elapsed_and_no_run_stop` in `tests/factory_dashboard/test_stacks_routes.py`.
- `factory_dashboard/static/projects.js` finds Logs by `data-tail` and Run by `data-opens-tail`: keep both attributes, `data-opens-tail` on a Run that can be pressed only.

### Done when
- in a browser at 390 px and at 1280 px wide, the row has the same height when stopped, with Run pressed and unanswered, starting with and without a build line, starting with its command over and the container not healthy yet (its detail, such as "Up 3 seconds (health: starting)", goes in the status line), running with a port, with Stop pressed and unanswered, and stopping; Run or Open, Stop and Logs keep the same position and size in all of them
- at 390 px, with a build line of 60 characters or more, the row's right edge stays inside its plate and the page has no sideways scroll, in the list and in the open Archived bay; the same for a crashed app with a long reason, and with its work order under a long title
- Run can be pressed only when the app is neither busy nor up, Stop only when it is up and not busy; otherwise each shows switched off; Open shows when it does today, in Run's place
- a busy row says what it is doing, for how long, and the build's last line, on one line cut with an ellipsis; a press shows "starting…" or "stopping…" in that same line
- a busy row's own refresh, while it waits for its answer, hides no button and changes no word
- a crashed app or a failed update still shows its full reason and "Plant and ask the lead to fix it" (or the work order), under the three buttons; a failed press still shows its error; without Docker the row shows its reason and no buttons
- `.doing` and `.lastline` are gone from the row and from the styles
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
