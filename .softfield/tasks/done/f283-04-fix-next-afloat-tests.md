---
id: f283-04-fix-next-afloat-tests
milestone: f283-the-current-planning-search-reloads-the
difficulty: 2
depends_on: []
files:
  - tests/factory_dashboard/test_board.py
tests:
  - tests/factory_dashboard/test_board.py
finding: checkpoint-20261208-011255-1
tests_only: true
area: factory
---

### Goal
The Find plate's tests check what f283-03's Done when asks: each press of ‹ and Next › lands on the right card, the plate's count, and the plots' tags on ×.

### Context
- f283-03's tests are at the end of `tests/factory_dashboard/test_board.py`. `test_the_plate_next_and_prev_step_through_lit_cards_round` presses Next › and ‹ and asserts nothing after; `test_at_390_wide_the_plate_and_back_to_top_do_not_overlap` asserts only `if plate.is_visible() and to_top.is_visible()`, so it passes when either is hidden; `test_clear_on_the_plate_clears_the_box_the_light_the_tags_and_the_plate` never checks the plots' tags (`.plot .hits`); `test_the_plate_says_how_many_lit_and_what_was_typed` checks "2 of 2" with `in`.
- Follow `_next_to` and `test_next_brings_each_lit_card_into_view_in_turn_then_the_first_again` in the same file: wait until the focused card is the expected key and wholly on screen. `box.fill("bug-4")` lights 3 cards, in the order `_order(page, "planted")` gives.
- The plate is `#find-plate` in `factory_dashboard/templates/board.html`; its words are `[data-where]` and `[data-what]`.

### Done when
- with "bug-4" and the form out of view, the plate's Next › goes to the 1st, 2nd, 3rd, then the 1st lit card, and ‹ from the 1st goes to the 3rd, each awaited as `_next_to` does; on the 2nd the plate reads exactly "2 of 3 lit"
- after two presses on the plate, the box's own Next › (scrolled back up) goes to the 3rd card
- at 390 px with "bar" typed and the page scrolled down, the plate and Back to top are both asserted visible first, then don't overlap
- × also leaves every `.plot .hits` tag hidden
- the plate's words are asserted whole (`==`), never with `in`
- the listed `tests:` pass
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 779
gate_failures: []
tokens: 386835
```
