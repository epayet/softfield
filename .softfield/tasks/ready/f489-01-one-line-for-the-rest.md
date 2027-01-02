---
id: f489-01-one-line-for-the-rest
milestone: f489-runs-draws-all-1-457-runs
difficulty: 3
depends_on: []
files:
  - factory_dashboard/queries.py
  - factory_dashboard/jobs.py
  - factory_dashboard/templates/jobs.html
  - factory_dashboard/templates/_partials/latest_line.html
tests:
  - tests/factory_dashboard/test_jobs.py
---

### Goal
The line under the Jobs list links to all the jobs, drawn by a shared piece that Runs and Tickets will use next.

### Context
The picture to build is Proposed under "Jobs" in `.softfield/cards/f489-mockup/latest-200.html`. Read D1 and D2 in `.softfield/cards/f489-runs-draws-all-1-457-runs.md`.
- Move `SHOWN` from `factory_dashboard/jobs.py` to `factory_dashboard/queries.py`, beside `EASY_LEAD_UP_TO`, and name it `LATEST`.
- The new `factory_dashboard/templates/_partials/latest_line.html` holds one macro, `latest_line(shown, total, href)`, written and imported as `page_plate` in `factory_dashboard/templates/_partials/page_plate.html`. Its paragraph is `<p class="shown">`, whose link is already tall enough for a thumb. It takes the place of the `{% if total > jobs | length %}` line in `factory_dashboard/templates/jobs.html`.
- `def list_jobs` in `factory_dashboard/jobs.py` takes one more argument, `every_row: bool = False`, which leaves the `LIMIT` out. The page sets it on `rows=all`.
- The address is built as `all_href` is in `def jobs_page`. **`all=1` already means "with the checks that Claude is back": it stays as it is, and `rows=all` is separate.** When the page has `all=1`, the new link keeps it.
- `client_with_overflow` in the test file has 217 jobs.

### Done when
- with 217 jobs, `/jobs` lists 200 and the line under them reads "the 200 latest of 217 · show all ›"
- that link opens a page listing all 217, with no such line on it
- with an agent chosen and `all=1` in the address, the link keeps both
- with 200 jobs or fewer there is no line
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
