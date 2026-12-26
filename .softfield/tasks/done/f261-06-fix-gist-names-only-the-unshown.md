---
id: f261-06-fix-gist-names-only-the-unshown
milestone: f261-the-review-notes-on-the-planning
difficulty: 3
depends_on: []
agent: developer
finding: f261-the-review-notes-on-the-planning-C3-1
files:
  - factory_dashboard/sheet.py
  - tests/factory_dashboard/test_sheet.py
tests:
  - tests/factory_dashboard/test_sheet.py
---

### Goal
"The whole review ›" on a card's thread never says "What changed", because the thread now shows it.

### Context
Read `.softfield/cards/f261-the-review-notes-on-the-planning.md` (D7).
- `_review_gist` in `factory_dashboard/sheet.py` still says "What changed" for a sheet with no `done_check`, as many old sheets are.
- `_review` in the same file picks the Not yet lines out of `_done_check` itself; `done_when_tally`, which the card's page uses, already returns them.
- In `tests/factory_dashboard/test_sheet.py`, these tests check less than their names say:
  - `test_a_sheet_with_done_check_shows_tally_and_your_check_not_yet` no longer checks the Not yet line's words, nor that the Your check line is absent.
  - `test_what_changed_is_a_closed_fold_with_point_count` checks neither the fold's content nor that it is above How to test.
  - `test_the_short_plate_has_no_horizontal_scroll_on_a_phone` has no What changed in its sheet, so it never opens that fold.

### Done when
- a sheet with What changed and no `done_check` has a link gist without "What changed"; it still counts the decisions made along the way and names what it cost
- a sheet with a `done_check` still says "Done when, line by line"
- a test checks that the Not yet line's words show under In short and the Your check line's words don't
- a test checks that What changed holds its points and comes above How to test
- the browser test opens What changed, holding a long word, and finds no horizontal scroll at 390 px
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1258
gate_failures: []
tokens: 1563832
```
