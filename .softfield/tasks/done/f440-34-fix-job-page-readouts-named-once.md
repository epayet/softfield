---
id: f440-34-fix-job-page-readouts-named-once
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
agent: lead
---

### Goal
A job's readouts are named in one place, its box is never empty, and the job page's styles touch no other page.

### Context
A checkpoint on `.softfield/tasks/done/f440-20-fix-job-page-says-refused-once.md` found:
- `factory_dashboard/static/dashboard.css` gained a rule `.stations { flex-wrap: wrap; }` under no page's class. It also reaches the setup stations of the Projects page and the setup strip (`factory_dashboard/templates/base.html`), which did not wrap before. `.job-page .stations` already wraps.
- The readouts are still named twice: in `factory_dashboard/templates/job.html` and in `def _has_readouts` in `factory_dashboard/web.py`. One list of the readouts that have a value, built in `factory_dashboard/jobs.py`, serves both, and the helper goes.
- The two disagree: a job whose only number is 0.0 minutes draws an empty box.
- `test_job_page_no_checks_panel_when_no_gates` was deleted, so nothing says a job with no checks has no "Checks" heading.
- `test_job_page_check_seconds_format` reads neither a station's lamp nor its title.
- `test_job_page_readouts_show_all_eight_in_order` repeats the whole-list test above it, more weakly.
- `test_job_page_stations_wrap_at_390px` draws five checks.

### Done when
- the Projects page's setup stations don't wrap: a browser test reads their computed `flex-wrap` as `nowrap`
- a job that ended the moment it started, with no other number, draws no readouts box
- the whole-list readouts test still passes, and the weaker repeat is gone
- a job with no checks has no "Checks" heading
- the 0.4 s and 2 s stations each have their own lamp (`ok` or `no`) and their own log as the title
- in a browser at 390 px wide, a job with eight checks draws them on more than one row, and the page doesn't scroll sideways
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 2
```
