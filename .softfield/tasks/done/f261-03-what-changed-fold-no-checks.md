---
id: f261-03-what-changed-fold-no-checks
milestone: f261-the-review-notes-on-the-planning
difficulty: 3
depends_on: []
agent: developer
files:
  - factory_dashboard/sheet.py
  - factory_dashboard/templates/thread.html
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_sheet.py
tests:
  - tests/factory_dashboard/test_sheet.py
---

### Goal
The review on a card's thread shows What changed as a closed fold, and no longer shows the "met / your check" count or the Your check quotes.

### Context
Read `.softfield/cards/f261-the-review-notes-on-the-planning.md` (D6, D7) and build notes 1, 2, 4 and 5 of Proposed in `.softfield/cards/f261-mockup/review-folds.html`. Its dashed outlines and green notes belong to the mock-up. Note 3, Lessons and memory, is the next ticket.
- `factory_dashboard/sheet.py`: `_review` already renders `changed` into `html`; pass it on `Review` with its count from `_items`. `Review.tally` and `Review.checks` go; the thread needs only the Not yet lines, which `done_when_tally` already returns. `_review_gist` names what the thread doesn't show.
- `done_when_tally` stays as it is for the card's page (`factory_dashboard/card.py`).
- `factory_dashboard/templates/thread.html`, the `{% if review %}` section: the How to test fold (`<details class="part">`) is the example for What changed, which goes just above it. Not done yet uses the `ul.checks` already there.
- `factory_dashboard/static/dashboard.css`: the `.thread-page #review .tally` rules go; `.checks` stays.
- These tests in `tests/factory_dashboard/test_sheet.py` say the old behaviour, so change them: `test_a_sheet_without_in_short_shows_first_sentence_of_changed` (look only inside the In short plate), `test_what_changed_and_along_the_way_are_not_on_the_thread`, `test_the_whole_review_link_has_a_gist`, `test_the_short_plate_has_no_horizontal_scroll_on_a_phone` (it looks for `.tally`; keep its long word, in a Not yet line), `test_a_sheet_with_done_check_shows_tally_and_your_check_not_yet` and `test_a_sheet_without_done_check_shows_no_tally`.

### Done when
- What changed is a closed fold above How to test, its summary counting "4 points" ("1 point" for one); text that isn't in bullets has no count; a sheet without it has no fold
- the thread shows no count of met, your check or not yet, and none of the Met and Your check lines
- a Not yet line still shows, right under In short, labelled "Not done yet"; with none, nothing shows there
- "The whole review ›" says "Done when, line by line" when the sheet has a `done_check`, then the decisions made along the way and what it cost as before, and no longer "What changed"
- with a round, the What changed fold and the Not done yet line sit inside "The whole card, as it is now" with the rest
- the card's own page, `/milestones/…`, is unchanged
- no horizontal scroll at 390 px with What changed open
- `Review.tally`, `Review.checks` and the `.tally` styles are gone
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2780
gate_failures: []
tokens: 5340968
```
