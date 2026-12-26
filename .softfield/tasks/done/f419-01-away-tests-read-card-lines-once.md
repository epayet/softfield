---
id: f419-01-away-tests-read-card-lines-once
milestone: f419-clean-ups-from-reviews-3
area: factory
difficulty: 2
tests_only: true
depends_on: []
files:
  - tests/factory_dashboard/test_overview.py
tests:
  - tests/factory_dashboard/test_overview.py
---

### Goal
One helper returns the away panel's card lines as text, and the five tests that copy those lines call it.

### Context
All in `tests/factory_dashboard/test_overview.py`, a long file: go to the places by name.
- Add `_away_cardlines(html: str) -> list[str]` just after `def row_text`: the text of each `<div class="cardline">` in the away section, built from `section_raw` and `row_text`.
- The five tests with the copied `re.findall(r'<div class="cardline">.*?</div>', …)`:
  - `test_the_away_panel_follows_since_and_links_each_merged_ticket`
  - `test_finished_shows_time_when_same_day`
  - `test_no_merged_by_shows_no_name_no_label_but_finished_and_took`
  - `test_away_card_shows_first_try_when_all_were_first_try`
  - `test_away_card_line_has_timespan_and_cost`
- Each expects exactly one line today (`len(cardlines) == 1`): `[line] = _away_cardlines(html)` keeps that check.
- **Change only those lines: every assertion on the line's words stays as it is.**

### Done when
- the pattern `<div class="cardline">.*?</div>` is written once in the file, in the helper
- each of the five tests still fails when the panel has no card line or two, and still checks the same words, the "not in" ones included
- the comments in the first test that say why there is one line stay
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 530
gate_failures: []
tokens: 215836
```
