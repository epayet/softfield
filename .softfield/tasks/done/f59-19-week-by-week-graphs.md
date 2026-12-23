---
id: f59-19-week-by-week-graphs
milestone: f59-periodic-review-of-the-factory
difficulty: 5
depends_on: [f59-18-signed-off-links, f59-20-fix-project-box-options]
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
Every number in the tiles has a full-size graph over the weeks lower on the Reports page, where any week can be read by hovering or tapping (F59 D19).

### Context
- The picture to build: `.softfield/cards/f59-mockup/reports-v3.html`, Proposed, Week by week. The page draws with ECharts, as today's two graphs do; the mock-up's own SVG is only a picture.
- The data: `charts` in `factory_dashboard/reports.py` already gets every `Week` of the scope; add the new graphs' numbers there, reading `TILE_NUMBERS` where a tile has the number, so tile and graph can't disagree. No new read of the database (D10). The drawers go beside `report-hours` in `factory_dashboard/static/charts.js`.
- The block is titled "Week by week" and stands where the two graphs are today. Its order follows the tiles:
  1. `report-finished`: tickets merged (bars, `--ink-2`), milestones done (line, `--fg`)
  2. `report-dollars`: Claude's dollars stacked by kind of job: planning replies, lead tickets, reviews, everything else, as four strengths of `--opus`; hovering adds the total. `report-roles` carries every week's rows as `weeks`, which nothing reads: move them here
  3. `report-roles`, as today: the shown week only
  4. `report-attempts`: passed (`--qwen`) and not passed (`--rule`), stacked; hovering adds the pass rate
  5. `report-trouble`: timeouts (bars, `--ink-2`), escalations (line, `--opus`)
  6. `report-savings`: bars in `--ink-2`, below zero too
  7. `report-hours`, as today
  8. `report-owner`: the owner's hours (bars, `--owner`), the median wait (line, `--muted`)
- Every graph over the weeks marks the shown week with a dashed `--hazard` line, `report-hours` too. The hover box starts with "Week of 14 Dec" and names each number with its unit; a week with no number says so ("not recorded", "no attempts", "nothing waited"), never 0.
- Each graph is about 250px high and names its colours below it, as today's do. No new colour. Both themes: colours come from the tokens through `colours()`, and `redrawAll` redraws on a theme change.
- Each tile becomes a link to its graph on the same page. The tiles' look, size and small lines stay (the owner likes them); a graph scrolled to isn't hidden under the sticky top bar.
- Several tests in `tests/factory_dashboard/test_reports.py` wait for exactly two drawn charts, and `_tiles` reads each tile's opening `<div>`: update them.

### Done when
- the page has the eight graphs in the order above, for the whole factory and for one project (whose graphs start at its first week)
- for every week, each graph's numbers are the tiles' numbers of that week, and the kinds of job add up to Claude's dollars
- in a browser, hovering a week on a graph shows that week's date and numbers, and on a phone a tap does
- a week before the first recorded press reads "not recorded", and a week with no developer attempt "no attempts"
- the shown week is marked on every graph over the weeks, also when an older week is shown
- tapping a tile brings its graph into view
- on a phone, nothing but the table scrolls sideways
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
