---
id: f489-02-runs-latest-200
milestone: f489-runs-draws-all-1-457-runs
difficulty: 4
depends_on: [f489-01-one-line-for-the-rest]
files:
  - factory_dashboard/runs.py
  - factory_dashboard/templates/runs.html
tests:
  - tests/factory_dashboard/test_runs.py
---

### Goal
The Runs page lists the 200 latest runs, with a link to all of them.

### Context
The picture to build is Proposed under "Runs" in `.softfield/cards/f489-mockup/latest-200.html`. Read D1 to D3 in `.softfield/cards/f489-runs-draws-all-1-457-runs.md`.
- The example to follow is the Jobs page as f489-01 left it: `def list_jobs` and `def jobs_page` in `factory_dashboard/jobs.py`, and the `latest_line` macro in `factory_dashboard/templates/jobs.html`. Use the same macro and the same `LATEST` from `factory_dashboard/queries.py`.
- Today `def list_runs` in `factory_dashboard/runs.py` reads every run and `def runs_page` drops those with no job in Python. Let SQL do both: a count of all runs, a count of the runs with a job, and the rows with a `LIMIT`, those with no job left out before it.
- The plate keeps counting every run with work, and the "left out" line every run without, not only those listed.
- **`all=1` already means "with the runs that did nothing": it stays as it is, and `rows=all` is separate.** When the page has `all=1`, the new link keeps it.
- The line goes right under the table, above the "left out" line.

### Done when
- with 205 runs with work, `/runs` lists the 200 latest and the line reads "the 200 latest of 205 · show all ›", while the plate says 205
- that link opens a page listing all 205, with no such line on it
- with runs that did nothing as well, `/runs?all=1` lists the 200 latest of every run, and its "show all" link lists them all, those included
- with 200 runs or fewer there is no such line
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
