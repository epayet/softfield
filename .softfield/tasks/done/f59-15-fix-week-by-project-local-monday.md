---
id: f59-15-fix-week-by-project-local-monday
milestone: f59-periodic-review-of-the-factory
difficulty: 4
depends_on: [f59-09-week-by-project]
files:
  - factory_dashboard/reports.py
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/factory_dashboard/test_reports.py
finding: f59-cp4
---

### Goal
`by_project` counts the same week as every other number on the Reports page: Monday 00:00 to Monday 00:00 in local time, from the page's one read of the jobs (F59 D2, D10).

### Context
- The fault: `by_project` in `factory_dashboard/reports.py` compares `started` and `ended` with a bare date as text, in SQL. The runner stores UTC, so in Paris a job started Monday 00:10 local is stored as Sunday 22:10 and lands in the week before; `week` puts it in the right one. It also reads the jobs with a query of its own, so calling it from the page would add a second read, where f59-06 had brought the page down to one.
- The pattern to follow, in the same file: `week` builds a `_book` and hands it to `_week`. Do the same: `by_project(conn, projects, monday)` keeps its signature and what it returns, and hands a book to a new `_by_project(book, projects, monday)`, which f59-10 will call with the page's own book. `book.jobs` and `book.milestones` are already bucketed by local Monday, and each row has its `project`.
- `_book` reads the milestones without `state` and `title`: add both to its query. `Week.milestones_done` keeps counting every ended milestone, as today.
- Order `signed_off` by the moment (`queries._time`), not by the text.
- In `tests/factory_dashboard/test_reports.py`: `_by_project_fixture` is used by no test; remove it.
- The trap: dashboard tests run in UTC, where this fault can't show. Take the `paris` fixture (`tests/factory_dashboard/conftest.py`) as the test's argument, and store the times as the runner does, in UTC: `_at(10, 19, 0, 10).astimezone(UTC)`. With `_at(…)` alone the text starts with the local date and the test passes on main.

### Done when
- in Paris, with times stored in UTC: a job started Monday 19 Oct 00:10 local is in `by_project`'s week of 19 Oct and not in the week of 12 Oct; one started Monday 26 Oct 00:10 local is not in the week of 19 Oct
- the same two edges hold for a done milestone's `ended` and `signed_off`
- on that data, each project's `merged` equals the sum of `week(conn, [project], monday).merged` for the same Monday
- `_by_project`, given a book, runs no SQL statement (count them with `set_trace_callback`, as `test_reports_on_the_live_size_reads_the_jobs_table_at_most_twice` does)
- the existing `by_project` tests pass with their assertions unchanged
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 5339
gate_failures: ['mypy', 'stopped']
tokens: 7050460
```
