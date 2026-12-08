---
id: f368-01-planted-to-build-on-the-card-page
milestone: f368-show-planted-to-build-on-the
difficulty: 2
depends_on: []
files:
  - factory_dashboard/board.py
  - factory_dashboard/templates/milestone.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_board.py
  - tests/factory_dashboard/test_milestones.py
area: factory
---

## Goal
A card planted to build says so on its own page, as on the board: the hazard stripe across the head's top and "planted to build" after its keys. The board's query for it becomes one function the other pages can call.

## Context
- The picture to build: `.softfield/cards/f368-mockup/planted-to-build-everywhere.html` (Proposed, the first part).
- Read `.softfield/cards/f368-show-planted-to-build-on-the.md`, D1, D2 and D5.
- The query to move: the `built` set in `_cards`, `factory_dashboard/board.py` (F350 D1).
- The page: the `#card-head` header in `factory_dashboard/templates/milestone.html`; its `card` is the board's `Card` from `milestone_card`, which already has `built`.
- The example to follow: `.card.built::before` and `.card-built` in `factory_dashboard/static/dashboard.css` (F350 D3), and `#card-head`'s own rules there.

## Done when
- `board.py` has `built_cards(conn, project) -> set[str]`, the short card keys in lower case whose thread (archived or not) has a runner line starting with `BUILT`; `_cards` uses it and no longer holds its own query; the board's tests still pass unchanged.
- A built milestone's page has `#card-head` with the class `built` and a `card-built` tag "planted to build" at the end of its `card-meta` line; a hand-approved milestone's page has neither.
- `#card-head.built` draws a 6 px `var(--stripe)` band across its top, as in the mock-up, with no new token and no status colour.
- It looks as in the mock-up at 390 px and on a wide screen.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1421
gate_failures: []
tokens: 4365073
```
