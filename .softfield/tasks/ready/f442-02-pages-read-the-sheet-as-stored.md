---
id: f442-02-pages-read-the-sheet-as-stored
milestone: f442-about-235-reviewed-cards-show-the
area: factory
difficulty: 1
depends_on: [f442-01-a-sheet-ends-at-the-marker-line]
files:
  - factory_dashboard/sheet.py
  - tests/factory_dashboard/test_sheet.py
tests:
  - tests/factory_dashboard/test_sheet.py
---

### Goal
The pages read a review's stored sheet as it is, since the runner now stores it without the marker lines.

### Context
D2 in `.softfield/cards/f442-about-235-reviewed-cards-show-the.md`.
- `stored_sheet` in `factory_dashboard/sheet.py` calls `before_report` on every section. Remove the call and its import: the function only reads the JSON, and still returns None for a sheet that isn't there. Its docstring says just that.
- `test_the_runners_report_markers_never_show` in `tests/factory_dashboard/test_sheet.py` stores a sheet with the marker lines, which the runner no longer does: remove that test. `tests/runner/test_milestone.py` now tests that the lines are never stored.
- Keep the test of an idea that quotes the markers.

### Done when
- `before_report` and `REPORT_START` are nowhere in `factory_dashboard/`
- `stored_sheet` returns the stored sheet unchanged, and None when nothing is stored, pinned by a test in `tests/factory_dashboard/test_sheet.py` with a section that ends in a marker line; it fails without the change
- every other test in `tests/factory_dashboard/test_sheet.py` keeps its assertions
- all gates pass (see `docs/workflow.md`)
