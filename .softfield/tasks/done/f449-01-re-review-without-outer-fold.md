---
id: f449-01-re-review-without-outer-fold
milestone: f449-i-don-t-get-the-whole
area: factory
difficulty: 2
depends_on: []
files:
  - factory_dashboard/templates/thread.html
tests:
  - tests/factory_dashboard/test_sheet.py
---

### Goal
A re-review on a card's thread shows its sections straight under the round, without the outer fold "The whole card, as it is now".

### Context
D1 and D2 in `.softfield/cards/f449-i-don-t-get-the-whole.md`. The picture to build: `.softfield/cards/f449-mockup/re-review.html`, Proposed (its green outlines and notes are the mock-up's, not the page's).
- All of it is in the section with `id="review"` of `factory_dashboard/templates/thread.html`. `review.round_no` is set only when the review has a round.
- The outer `<details>` opens after the `not_done_yet` block and closes after Lessons and memory, each under `{% if review.round_no %}`. Both go; the sections inside stay as they are.
- "Not done yet" is then drawn once, straight after In short, with or without a round, so the `{% set not_done_yet %}` block isn't needed.
- No CSS changes: the `details.part` folds already have their look.
- Four tests in `tests/factory_dashboard/test_sheet.py` pin the outer fold and change with it: `test_not_done_yet_shows_with_a_rounds_fold_closed`, `test_a_round_with_asked_shows_its_heading_and_quoted_messages`, `test_needs_your_answer_is_open_and_visible_with_a_round` and `test_sign_off_and_whole_review_stay_outside_the_fold`. Rewrite what they say about the fold, their names and docstrings included; keep their other assertions.

### Done when
- with a round, In short is visible with nothing tapped (a browser test), below the round's text and below Needs your answer when there is one
- with a round, one tap on "Ideas from this review" shows the ideas, and no fold of these sections sits inside another
- with a round, the two folds read "What changed, all rounds" and "How to test, all rounds", with their counts as today; without a round they read "What changed" and "How to test"
- "Not done yet" shows once, after In short, with and without a round
- "The whole card, as it is now" is nowhere on the page
- without a round, the section is as before; Sign off and "The whole review" still show with every fold closed
- at 390 px, a review with a round doesn't scroll sideways
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2569
gate_failures: []
tokens: 2586716
```
