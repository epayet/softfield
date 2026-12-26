---
id: f441-01-dollars-written-one-way
milestone: f441-clean-ups-from-reviews-10
area: factory
agent: lead
difficulty: 2
depends_on: []
files:
  - factory_dashboard/queries.py
  - factory_dashboard/app.py
  - factory_dashboard/reports.py
  - factory_dashboard/sheet.py
  - factory_dashboard/static/charts.js
  - runner/report.py
  - runner/prompts.py
  - .softfield/developer.md
  - tests/runner/test_prompts.py
  - tests/factory_dashboard/test_queries.py
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/runner/test_prompts.py
  - tests/factory_dashboard/test_queries.py
  - tests/factory_dashboard/test_reports.py
  - tests/factory_dashboard/test_sheet.py
  - tests/runner/test_report.py
---

### Goal
One function writes an amount of dollars, for the pages, a milestone's report and the weekly report's brief, so a loss reads "-$31.48" everywhere.

### Context
D1 in `.softfield/cards/f441-clean-ups-from-reviews-10.md`.
- Move `def usd` from `factory_dashboard/app.py` to `factory_dashboard/queries.py`, beside `def signed`. **Not the other way round:** `runner/report.py` must not import `factory_dashboard/app.py`, which loads FastAPI.
- `factory_dashboard/app.py` keeps its `usd` template filter. `factory_dashboard/reports.py` and `tests/factory_dashboard/test_reports.py` import `usd` from its new place (mypy is strict: no import through another module).
- `def _usd` in `runner/report.py` goes: the same line.
- `def _dollars` in `runner/prompts.py` goes: it has no case for a loss, so `def week_numbers` says "Savings: $-31.48 net" today.
- `factory_dashboard/sheet.py` writes the format by hand twice, for the cost and for the review's share: use `usd`.
- The comment in `factory_dashboard/static/charts.js` that names `usd` says where it lives now.
- While in the lead's files: `.softfield/developer.md` has a note pointing at `with_clog` in `tests/factory_dashboard/test_overview.py`, which is gone. Remove the note.

### Done when
- `usd` is defined once, and `_usd` and `_dollars` are nowhere in `runner/`
- a new test in `tests/runner/test_prompts.py`: a week with negative savings reads "-$31.48 net" in `week_numbers`, and so does the week before's; it fails without the change
- a new test in `tests/factory_dashboard/test_queries.py` pins `usd`: 1234.5 is "$1,234.50", -5 is "-$5.00", and -0.004 is "$0.00"
- every page and `runner report` show the same amounts as before; existing tests keep their assertions
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass (see `docs/workflow.md`)
