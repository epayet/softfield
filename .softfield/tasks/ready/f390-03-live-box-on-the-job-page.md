---
id: f390-03-live-box-on-the-job-page
milestone: f390-having-the-possibility-to-watch-a
difficulty: 4
depends_on: [f390-01-job-transcript-reader, f390-02-tail-stays-at-bottom-shared, f265-09-logs-box-scroll-holds-nothing, f440-20-fix-job-page-says-refused-once]
files:
  - factory_dashboard/jobs.py
  - factory_dashboard/templates/job.html
  - factory_dashboard/templates/_partials/transcript.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_jobs.py
---

## Goal
A job's page opens with a Live panel: the job's transcript in a box like an app's Logs box, new lines every 5 s while it runs, all of it once it has ended (F390 D3).

## Context
- `.softfield/cards/f390-having-the-possibility-to-watch-a.md`: D3 (the panel, the route, the poll, each kind's look), D2 (`Entry`'s kinds).
- The picture to build: `.softfield/cards/f390-mockup/live-box.html`, Proposed.
- The reader f390-01 built, factory_dashboard/transcript.py, gives the entries (its transcript function, D2); `jobs.log_path` is relative to the project's repo, as `get_job_detail` in `factory_dashboard/jobs.py` reads it.
- The worked example: `factory_dashboard/templates/_partials/app_row.html`'s Logs box and its route `logs_tail` in `factory_dashboard/stacks_routes.py`; the `.tail` styles in `factory_dashboard/static/dashboard.css`. New styles use the tokens only, never a status colour.

- Since f265-08 the Logs box no longer asks `window.liveIdle()`: don't copy its trigger for this box's; the Done when below says what this one holds for.

## Done when
- `GET /jobs/{id}/transcript` answers an HTML partial of the job's last 200 entries; an unknown job is 404; a job with no log or an empty one says "Nothing written yet".
- A running job's page has the Live panel first (`id="live"`), its box polling that route every 5 s only while the page is visible and `window.liveIdle()` holds.
- An ended job's page draws every entry in the box once, with no poll attribute.
- Each kind has its mark and look as in the mock-up, and the panel says what each mark means.
- Entry text is escaped (a log line holding `<script>` shows as text).
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
