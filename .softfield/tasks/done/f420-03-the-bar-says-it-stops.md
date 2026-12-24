---
id: f420-03-the-bar-says-it-stops
milestone: f420-now-that-that-we-can-safely
difficulty: 3
depends_on: [f420-02-pause-stops-the-job-in-hand]
files:
  - factory_dashboard/app.py
  - factory_dashboard/queue.py
  - factory_dashboard/templates/_partials/bar_status.html
  - factory_dashboard/templates/_partials/pause_request.html
tests:
  - tests/factory_dashboard/test_app.py
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_projects.py
  - tests/factory_dashboard/test_queue.py
  - tests/factory_dashboard/test_requests.py
agent: lead
area: factory
---

### Goal
The pages say that Pause stops the job in hand and keeps its work, not that it waits for the job to end.

### Context
- Read `.softfield/adr/64-a-pause-stops-the-job-in-hand.md`. Words only: no element, colour or layout changes.
- `factory_status` in `factory_dashboard/app.py` builds the words shown once a pause is asked (`Status.pausing`), and the sign in `factory_dashboard/templates/_partials/bar_status.html` shows the same words at the tap. The two must stay equal: `test_the_pause_sign_shows_at_the_tap_what_the_server_then_says` pins it.
- The project's own pause: `factory_dashboard/templates/_partials/pause_request.html`. The archive's line in `factory_dashboard/templates/_partials/archive_way.html` says the same today and stays: an archive still waits for the job.
- The Queue page's On its way: `WAY` in `factory_dashboard/queue.py`.
- About 16 assertions in `tests/factory_dashboard/test_app.py` name the old words ("Pause after this job", "Pausing after …").

### Done when
- the ⏸ sign's name and title are "Pause now: the job stops, its work is kept"
- with a job running, the words once asked are "Pausing: stopping f1-04-live", with " · coucou" after it when there are several projects; a planner's reply reads "Pausing: stopping the lead's reply", a review "Pausing: stopping review F158", a setup "Pausing: stopping the setup of travel-companion"
- while the runner does its own work with no job in hand, they are "Pausing after check-all · f1-04-live", as today
- with nothing running or waiting for Claude, they are "Pausing…"
- once the pause holds, the words are unchanged ("Paused by you since 11:40")
- on the Projects page, a project's pause on its way reads "On its way: if its job is running, it stops and its work is kept"; a resume on its way keeps today's line
- on the Queue page, a pause in On its way reads "the job in hand stops, then the line holds"
- no page says a pause waits for the job it is on
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
