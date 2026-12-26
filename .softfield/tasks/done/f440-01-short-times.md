---
id: f440-01-short-times
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 2
depends_on: []
files:
  - factory_dashboard/app.py
  - factory_dashboard/templates/jobs.html
  - factory_dashboard/templates/job.html
  - factory_dashboard/templates/runs.html
  - factory_dashboard/templates/run.html
  - factory_dashboard/templates/project.html
tests:
  - tests/factory_dashboard/test_queries.py
---

### Goal
The Jobs, job, Runs, run and project pages print a time as "26 Dec 10:36" instead of "2026-12-26T10:36:08.325522+00:00".

### Context
Decision D2 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- `def shown` in `factory_dashboard/app.py` is the `local` filter; with no form it returns the whole ISO time. Add a filter `when` beside it, registered in the same `templates.env.filters.update` call, that prints the local day, month and time.
- The five templates in `files:` are the only ones that use `local` with no form: each such use becomes `when`. Leave every `local("…")` with a form as it is.
- `test_the_runs_and_jobs_pages_print_local_times` in `tests/factory_dashboard/test_queries.py` pins the ISO form on these five pages; it now expects the short one, still in Paris time.

### Done when
- a time stored as `2026-10-29T08:00:00+00:00` prints "29 Oct 09:00" on the five pages with the machine's zone set to Paris
- no ISO time is left in the text of those pages; an empty time prints nothing
- a day under 10 has no leading zero: "1 Oct 09:00"
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 597
gate_failures: []
tokens: 391874
```
