---
id: f65-03-round-on-page
milestone: f65-what-happens-if-i-comment-on
difficulty: 4
depends_on: [f65-07-round-sheet]
files:
  - factory_dashboard/sheet.py
  - factory_dashboard/templates/thread.html
tests:
  - tests/factory_dashboard/test_sheet.py
---

### Goal
A card's page opens its review on the latest round: "Round N: what changed since your comment", the owner's messages quoted, then the rest of the sheet under "The whole card, as it is now".

### Context
Read `.softfield/cards/f65-what-happens-if-i-comment-on.md` (D3) and the picture `.softfield/cards/f65-mockup/round.html`, then `_SHEET`, `class Review` and `_review` in `factory_dashboard/sheet.py`, and the `#review` section of `factory_dashboard/templates/thread.html`. Then the tests of the review section in `tests/factory_dashboard/test_sheet.py`, the example to follow.
- Once a round's review is written (f65-07), the stored sheet (`milestones.signoff`, JSON) also has `round` (the lead's Markdown), `round_no` (N) and `asked` (a list of `{"at", "text"}`, the owner's messages, plain text, oldest first; it may be empty). Without `round`, the page is as today.

### Done when
- with a `round` in the sheet, the review section starts with "Round N: what changed since your comment", each message in `asked` quoted with its local time, then the round's text
- the sheet's other sections show below it in a closed fold, "The whole card, as it is now"; "Decisions waiting for you" stays outside the fold, since it needs an answer
- with an empty `asked`, the heading is "Round N: what changed since the last review" and nothing is quoted
- a message with HTML in it shows as text
- without a `round`, the section is unchanged
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 2387
gate_failures: []
tokens: 4147715
```
