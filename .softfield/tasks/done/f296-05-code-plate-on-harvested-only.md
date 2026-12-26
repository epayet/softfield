---
id: f296-05-code-plate-on-harvested-only
milestone: f296-show-each-milestone-s-net-code
difficulty: 1
depends_on: []
agent: developer
files:
  - factory_dashboard/board.py
  - factory_dashboard/templates/board.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_board.py
---

### Goal
On the board, only a harvested card shows its "Code" plate: on a planted or ripe card the number is noise to the owner.

### Context
Read D6 in `.softfield/cards/f296-show-each-milestone-s-net-code.md`. The picture to build is Proposed under "/board" in `.softfield/cards/f296-mockup/harvested-first.html`.
- The plate is `.card-code` in `card_link`, in `factory_dashboard/templates/board.html`; its words come from `code` on `Card` in `factory_dashboard/board.py`.
- "so far" and its style (`.card-code em` in `factory_dashboard/static/dashboard.css`) have no use left: remove them.
- The tests are under "the code plate" in `tests/factory_dashboard/test_board.py`.

### Done when
- a harvested card whose tickets come to +92 −13 still shows "Code +79 lines"
- a planted card with merged tickets and a ripe card show no plate
- "so far" is gone from the board's template and its style from the stylesheet
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 546
gate_failures: []
tokens: 348848
```
