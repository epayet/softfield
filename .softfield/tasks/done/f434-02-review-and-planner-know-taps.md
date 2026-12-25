---
id: f434-02-review-and-planner-know-taps
milestone: f434-let-a-card-s-before-and
agent: lead
difficulty: 3
depends_on: [f434-01-tap-before-a-picture]
files:
  - runner/prompts.py
  - runner/milestone.py
  - runner/instructions/lead.md
tests:
  - tests/runner/test_prompts.py
  - tests/runner/test_milestone.py
---

### Goal
The planner lists the taps a mock-up's state needs, and the review hears about a picture whose tap wasn't found.

### Context
Read D1, D4 and D6 in `.softfield/cards/f434-let-a-card-s-before-and.md`. Then `review_pictures` in `runner/milestone.py`, in `runner/prompts.py` the paragraph of `REVIEW` on the card's after pictures and the mock-up paragraph of `PLANNER` (its `## Before and after` sentence), and "A mock-up comes with its pages" in `runner/instructions/lead.md`. Follow `test_review_pictures_lists_only_the_after_pictures_taken` in `tests/runner/test_milestone.py` and `test_the_review_names_the_after_pictures_and_the_mockup_or_none` in `tests/runner/test_prompts.py`.

- `PLANNER` and lead.md: when the mock-up draws a state the page doesn't open in (a switch on, a fold open), list the page with its taps, the words on the control in double quotes: `/planning`, tap "Build", then "Fast lane". List the page plain too only when the card also changes how it opens. A link isn't a tap: list its address.
- `REVIEW`: a picture that failed because nothing had the words to tap is either a wrong word in the card's list (correct it there; the pictures are taken again) or a control the work left out (a finding).

### Done when
- the review's pictures line names each after picture that failed with its reason, beside the ones taken
- when every after failed, the line gives them and their reasons in place of "none"; a card with no pictures at all still gives "none"
- `PLANNER` and lead.md give the form of a tap and say when to list one, and the example they give is read by `pages` in `runner/shots.py` as an address with two taps
- `REVIEW` says what to do when a tap wasn't found
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
