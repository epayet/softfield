---
id: f477-01-remove-the-play-bar
milestone: f477-the-play-functionality-in-history-is
area: factory
difficulty: 2
depends_on: []
files:
  - factory_dashboard/templates/history.html
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_history.py
tests:
  - tests/factory_dashboard/test_history.py
---

### Goal
The History page has no Play bar, and the script, styles and tests that only served it are gone.

### Context
The picture to build is `.softfield/cards/f477-mockup/no-play-bar.html`, Proposed (without its green outline and note). Read D1 to D3 in `.softfield/cards/f477-the-play-functionality-in-history-is.md`.
- In `factory_dashboard/templates/history.html`, remove the `playbar` block and the whole script at the end. The "No jobs ran since" line, now in the block's `else`, stays for a stretch with no jobs.
- In `factory_dashboard/static/dashboard.css`, remove the `.history-page .playbar` rules, the `.history-page .job.now-ring` rule, their two comments and the `--now-ring` token. The `.fold` rules right after them stay.
- In `tests/factory_dashboard/test_history.py`, remove the tests of the bar, the speed choices, the steps and the page opening with no step on, with the `playing` fixture and the `ringed` helper.
- `test_the_folds_open_one_at_a_time_and_play_leaves_them_alone` also checks the folds: keep that part under a name without Play, on the `night` fixture, and keep the `shown` helper.
- The map's Replay is another feature and stays: change nothing in `factory_dashboard/templates/floor.html`, `factory_dashboard/static/factory.js` or `factory_dashboard/line_page.py`, nor the `.replay` rules in the CSS.

### Done when
- `/history` with jobs has no element with the id `playbar`, `play`, `prev`, `next`, `speed` or `readout`, and a test checks it
- a stretch with no jobs still says "No jobs ran since" and its time; a stretch with jobs doesn't
- choosing a stretch, folding a card and the link on each job line work as before
- the folds still open one at a time, checked in a browser test
- `now-ring` and `playbar` are nowhere in `factory_dashboard/`
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
