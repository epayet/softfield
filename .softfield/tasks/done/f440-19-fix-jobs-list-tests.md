---
id: f440-19-fix-jobs-list-tests
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 3
depends_on: []
files:
  - tests/factory_dashboard/test_jobs.py
tests:
  - tests/factory_dashboard/test_jobs.py
finding: f440-let-s-find-opportunities-to-reduce-C1
tests_only: true
---

### Goal
The Jobs list's tests check what each row and each filter says, and can fail.

### Context
A checkpoint on `.softfield/tasks/done/f440-03-jobs-list.md` found the code right and its tests weak: change only tests. The page is `factory_dashboard/templates/jobs.html`, its data `def list_jobs` and `def filter_options` in `factory_dashboard/jobs.py`.
- `test_failed_attempt_shows_failed_gate_name` asserts nothing: it looks for `href="/jobs/(\d+)"`, but every link goes on with `?project=…`, so no row ever matches. `test_no_filter_shows_all_jobs_newest_first` has the pattern that matches.
- In its fixture, `client_with_jobs`, the second value is the id of the one job with a failed check (`tests`). Other jobs failed with no check recorded, so "every other row says passed or running" is false.
- `test_jobs_page_shows_outcome_pills` and `test_jobs_page_has_select_filters` look for a string anywhere in the page, so a pill on the wrong row or a list with no values passes.

### Done when
- the row of the job with a failed check reads "failed" in the red pill with "tests" beside it, and no other row names a check
- a passed row's pill is the green one and the running row's is the plain one, each read in that job's own row
- the headings are asserted as a whole list, in order, with one project and with more than one
- each of the Agent, Role and Outcome lists is asserted as a whole list of its options, "any" first, and the chosen one is the one selected
- with a filter set, the plate's number is the number of jobs that match
- the listed `tests:` pass, with only tests changed
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1769
gate_failures: []
tokens: 2005694
```
