---
id: f440-36-fix-harvested-cards-no-meter
milestone: f440-let-s-find-opportunities-to-reduce
difficulty: 2
depends_on: []
files:
- factory_dashboard/templates/board.html
tests:
- tests/factory_dashboard/test_board.py
finding: f440-let-s-find-opportunities-to-reduce-harvested-meter
---

### Goal
A harvested card on the board shows no progress bar and no ticket count, as before this card.

### Context
`card_link` in `factory_dashboard/templates/board.html` left harvested cards out of the meter (`c.stage != "harvested"`) from the board's first version until f440-25 removed that test. The finding behind f440-25 was wrong: the card's rule is that a card with tickets keeps its bar and count **as today**, and a harvested card had none. This card is about showing less, so the condition goes back.

In `tests/factory_dashboard/test_board.py`, `test_a_harvested_card_with_tickets_shows_its_progress` asserts the wrong behaviour: turn it into the opposite (rename it, and fix its docstring). Its data (`f99-harvested`, three done tickets) is right.

### Done when
- a harvested card with tickets shows no `meter` and no `N of M tickets`
- a card with tickets in an earlier stage still shows both, one with none done included ("0 of 2 tickets")
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 469
gate_failures: []
tokens: 159065
```
