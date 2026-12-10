---
id: f59-05-report-ideas-reuse-review-ideas
milestone: f59-periodic-review-of-the-factory
difficulty: 3
depends_on: []
files:
  - factory_dashboard/reports.py
  - factory_dashboard/milestones.py
  - tests/factory_dashboard/test_reports.py
tests:
  - tests/factory_dashboard/test_reports.py
finding: f59-periodic-review-of-the-factory-F2
---

### Goal
A weekly report's ideas use the review's own `Idea` and its plant-state lookup, so a report idea planted with the owner's changed words shows them tagged "your words", as a review's does (F327).

### Context
- `factory_dashboard/reports.py` copies the review's idea code: its own `class Idea`, `_update_idea_states`, `_normalise_idea_text`, `_short_key` and `_get_factory_project`. The copy of the state lookup never sets `sent`, so a report idea never shows the owner's own words.
- The originals are in `factory_dashboard/milestones.py`: `Idea`, the `matching` function and the loop over `plants` at the end of `review_ideas`, `_update_idea_state` and `_factory_project`. Move that lookup out of `review_ideas` into one function that takes the ideas and returns them with their states; `review_ideas` and `ideas_from_read` both call it.
- `ideas_from_read` keeps its signature and builds `milestones.Idea`; delete the five copies from `reports.py`. `factory_repo` in `reports.py` stays (it returns the repo, not the name).
- In `tests/factory_dashboard/test_reports.py`, `_planted_idea`, `_travel_idea_client` and `_on_its_way_client` repeat the same repo and app set-up: make them one helper taking the read's text and the plant rows. A plant's text in a fixture is what `idea_vals` sends ("… From the report of the week of 19 Oct."), never "From F59's review.".
- Example of a plant with the owner's words: `test_a_plate_planted_with_changed_words_shows_them_and_the_leads` in `tests/factory_dashboard/test_thread.py`.

### Done when
- a report idea whose plant (`from` its id, done, "planted …") carries the owner's changed words shows them, tagged "your words", with "The lead wrote:" and the lead's line under them
- a report idea planted with the lead's words unchanged shows no "your words" tag
- `factory_dashboard/reports.py` defines no `Idea` class and no idea-state lookup of its own
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 3571
gate_failures: []
tokens: 10442220
```
