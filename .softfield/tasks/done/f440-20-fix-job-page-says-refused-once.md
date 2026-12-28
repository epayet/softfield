---
id: f440-20-fix-job-page-says-refused-once
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
depends_on: []
files:
  - factory_dashboard/jobs.py
  - factory_dashboard/web.py
  - factory_dashboard/templates/job.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_jobs.py
finding: f440-let-s-find-opportunities-to-reduce-C2
---

### Goal
A job's page says its refused commands once, its panels have the same headings as every other page, and its tests can fail.

### Context
A checkpoint on `.softfield/tasks/done/f440-04-job-page.md` found these in `factory_dashboard/templates/job.html`:
- Refused is a readout and also a row of the list under the peak context.
- The readouts are named twice: in the template and in `def _has_readouts` in `factory_dashboard/web.py`, which only this page uses. One list of the readouts that have a value, built in `factory_dashboard/jobs.py`, serves both; the helper goes from `factory_dashboard/web.py`.
- The headings became `h3`, with the look of `.panel > h2` copied into two blocks of the job page's CSS, without its stripe. `.panel > h2` in `factory_dashboard/static/dashboard.css` already draws them.
- Tests in `tests/factory_dashboard/test_jobs.py` that can't fail: `test_job_page_no_readouts_panel_when_all_none` looks for a class name in text whose tags are stripped (and its job has minutes, so it does have a readout); `test_job_page_no_checks_panel_when_no_gates` and `test_job_page_no_session_panel_when_no_session_or_log` look for `class="job-checks"` and `class="job-session"`, but the page writes `class="panel job-checks"`; `test_job_page_stations_wrap_at_390px` reads the stylesheet, not the page.
- The worked example for a phone's width: `test_on_a_phone_the_plate_is_low_and_the_page_keeps_its_width` in `tests/factory_dashboard/test_runs.py`.

### Done when
- a job with 3 refused commands shows "Refused" once, as a readout; the edits in a row without a test keep their words below
- the readouts are asserted as a whole list of (number, words) for a job that has all eight, in the order Minutes, Tokens read, Cached, Written, Cost, Steps, Requests, Refused
- a running job with no number yet draws no readouts box
- the panels' headings are `h2`, drawn by `.panel > h2`, and the copied heading rules are gone from the job page's CSS
- a job with no checks has no "Checks" heading, and one with no session or log has no "Session" heading; the same assertion finds each heading on a job that has them
- a check that took 0.4 s shows no seconds and one that took 2 s shows "2.0s", each read in its own station, with its own lamp and its own log as the title
- in a browser at 390 px wide, a job with eight checks draws them on more than one row, and the page doesn't scroll sideways
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 2
duration_s: 4883
gate_failures: ['tests-fail-on-main']
tokens: 10194268
```
