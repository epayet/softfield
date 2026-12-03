---
id: f298-07-away-tests-check-the-card-line
milestone: f298-after-the-queue-page-i-want
difficulty: 3
depends_on: []
files:
  - factory_dashboard/queries.py
  - factory_dashboard/history.py
tests:
  - tests/factory_dashboard/test_overview.py
  - tests/factory_dashboard/test_history.py
finding: f298-F1
area: factory
---

## Goal
The While you were away tests check each card line's own text again, and what the per-ticket rows used to need goes now that no page shows it.

## Context
- f298-04 rewrote the panel (`factory_dashboard/templates/_partials/away.html`) as one `.cardline` per card and loosened its tests in `tests/factory_dashboard/test_overview.py`:
  - `test_finished_shows_time_when_same_day`, `test_no_merged_by_shows_no_name_no_label_but_finished_and_took` and `test_away_card_line_has_timespan_and_cost` assert `"08:00" in away`; the panel's head reads "since 08:00", so that passes without any card line. The card line prints its span as `08:00–08:20` (an en dash).
  - `test_each_away_ticket_takes_the_panels_width` lost its count: with no `.cardline` on the page, `all(...)` over an empty list passes.
  - `test_the_away_panel_follows_since_and_links_each_merged_ticket` lost the check that tickets merged before the stretch (`away-a`, `away-early` in `write_away`) leave no line.
  - `test_away_card_shows_first_try_when_all_were_first_try` checks only `"first try" in away`.
- No template reads `AwayTicket.display_name`, `label`, `attempts`, `kind`, `took` or `title` any more, nor `_label` inside `away` in `factory_dashboard/queries.py`; only tests at `tests/factory_dashboard/test_overview.py` (around lines 2691–2706 and 2987) read them. `away_row` in `tests/factory_dashboard/test_overview.py` has no caller left. `away_cards` still uses `AwayTicket.ticket`, `merged_by`, `project` and `finished` (the sort in `away_every`).
- `agent_name` in `factory_dashboard/history.py` is the same function as `_display_name` in `factory_dashboard/queries.py`.

## Done when
- Each of those tests asserts the card line's own text (scoped to the `.cardline`, e.g. its span `08:00–08:20`, "1 merged, first try"), and fails when the line is missing; the width test asserts how many card lines it measures.
- The follows-since test checks that cards whose tickets merged before the stretch have no line.
- `AwayTicket` keeps only the fields something reads; `_label`, the tests of the removed fields and `away_row` go.
- `factory_dashboard/history.py` uses one display-name function shared with `factory_dashboard/queries.py`.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 3713
gate_failures: ['tests-fail-on-main', 'tests-fail-on-main']
tokens: 5852089
```
