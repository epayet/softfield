---
id: f59-06-reports-one-pass
milestone: f59-periodic-review-of-the-factory
difficulty: 5
depends_on: []
agent: lead
files:
  - factory_dashboard/reports.py
  - tests/factory_dashboard/test_reports.py
  - .softfield/cards/f59-periodic-review-of-the-factory.md
tests:
  - tests/factory_dashboard/test_reports.py
---

### Goal
The Reports page opens fast: every week's numbers come from one read of the database per page, not one per week, with the same numbers as today (F59 D10).

### Context
- `factory_dashboard/reports.py`: `series` calls `week` for every week; each `week` runs `_numbers` twice (the week and the one before), and each `_numbers` reads every job (`_jobs`), sorts them all again in `_last_attempts` and calls `queries.savings` per milestone; `owner_time` re-reads and re-sorts every `owner_requests` row, and `_first_recorded` reads them again. `_page` then calls `who_did_what`, which reads every job once more.
- The live metrics database today: 3,808 jobs, 2,460 owner requests, 247 ended milestones, 13 projects, 13 weeks.
- Measure first (the owner's rule): build a fixture of that size in `tests/factory_dashboard/test_reports.py` and time `GET /reports` on it with pytest's `--durations`, before and after; write both times under "As built (f59-06)" in `.softfield/cards/f59-periodic-review-of-the-factory.md`. Fix what the timing shows, not a guess.
- D1 holds: nothing is stored, no table, no cache file. Read jobs, milestones and presses once each, bucket them by `monday_of`, and build every `Week` from the buckets. `week(conn, projects, monday)` keeps its signature and its numbers: `runner/planner_job.py`'s `report_scopes` calls it.

### Done when
- for every week of a fixture with jobs, milestones and presses over four weeks, `series` gives the same `Week`s (every field, `previous` and `owner` too) as `week` did before the change
- `GET /reports` on the fixture of the live size reads the `jobs` table at most twice (a test counts the queries)
- the before and after times are in the card doc
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
