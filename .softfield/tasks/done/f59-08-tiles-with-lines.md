---
id: f59-08-tiles-with-lines
milestone: f59-periodic-review-of-the-factory
difficulty: 5
depends_on: [f59-07-week-select-box]
agent: lead
files:
  - factory_dashboard/reports.py
  - factory_dashboard/templates/reports.html
  - factory_dashboard/static/charts.js
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/factory_dashboard/test_reports.py
---

### Goal
Each tile of The week in numbers carries a small line of that number over every week, the shown week marked, so the evolution sits next to the number in the same order; the two graphs the lines repeat go (F59 D12).

### Context
- The picture to build: `.softfield/cards/f59-mockup/reports-v2.html`, Proposed, The week in numbers.
- `tiles` and `owner_tiles` in `factory_dashboard/reports.py` build the tiles; `series` gives every week's `Week` (oldest first). Draw each line as inline SVG from the server (a `points` string per tile), no script: dollars in `--opus`, the pass rate in `--qwen`, the owner's two in `--owner`, the rest in `--ink-2`; the shown week a small square in `--hazard`. A week with no value (no attempts, not recorded) leaves a gap.
- A key line under the tiles says what the square and the line mean ("this week · every week since <first>, oldest on the left").
- Remove the graphs "How helpful the local developer is" (`report-pass`) and "Claude's dollars and milestones done" (`report-spend`): their entries in `charts`, their panels in `factory_dashboard/templates/reports.html`, and their drawers in `factory_dashboard/static/charts.js`. "Where Claude's dollars went" and "Hours worked" stay.

### Done when
- every tile shows its line over the same weeks as the select box, with the shown week marked, also when an older week is shown
- a week with no developer attempt makes a gap in the pass-rate line, not a zero
- the page has no `report-pass` or `report-spend` graph, and `charts.js` no drawer for them
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
