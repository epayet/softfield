---
id: f440-12-board-says-it-once
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 4
depends_on: []
files:
  - factory_dashboard/templates/board.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_board.py
---

### Goal
The board opens on what works now and the stages, says each count once, and a card no longer repeats its stage's words.

### Context
The picture to build is Proposed under "/board" in `.softfield/cards/f440-mockup/say-it-once.html`. Read D4 in `.softfield/cards/f440-let-s-find-opportunities-to-reduce.md`.
- All in `factory_dashboard/templates/board.html`: `.board-head`, `.field-head`, `.stage-head`, `card_link` and `.field-foot`. The plots stay as they are: under 900 px they choose the stage.
- The fold is a `<details class="legend">`, as "How to read the allowance" in `factory_dashboard/templates/_partials/allowance.html`.
- In `tests/factory_dashboard/test_board.py`, "Read the review and sign off" is asserted in four places and one of them measures the line in a browser: they now check the card's link to its review.
- **Leave a bug card's "Set aside, won't run until you queue it ›" alone:** F231 changes it.

### Done when
- the board's name has no paragraph under it, and "The field" and its sentence are gone; the section keeps its `aria-label`
- a closed fold "How the board works" at the foot holds how to move a card, that nothing is sent before Send new order, and the legend's five entries; its two links stay outside
- a stage's head no longer gives its count; it keeps its words, "#1 first", how many are growing, "latest 4" for Harvested, and its Next line
- a ripe card has no action line; the whole card still links to its review
- every card with tickets keeps its progress bar and its count as today, one with none done included ("0 of 2 tickets" under an empty bar): the owner wants both
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1975
gate_failures: []
tokens: 5184676
```
