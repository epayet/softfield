---
id: f350-01-planted-to-build-on-the-board
milestone: f350-mark-cards-planted-to-build-on
difficulty: 3
depends_on: []
files:
  - factory_dashboard/board.py
  - factory_dashboard/templates/board.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_board.py
area: factory
---

## Goal
On the board, a card whose plan was approved on its own (planted to build) has a hazard stripe across its top and says "planted to build" beside its key, in every stage, and the legend says what the stripe means.

## Context
- The picture to build: `.softfield/cards/f350-mockup/built-on-the-board.html` (Proposed, and "Other states").
- Read `.softfield/cards/f350-mark-cards-planted-to-build-on.md`, D1 to D4.
- What counts: a runner message on the card's thread starting with `BUILT` from `runner/requests.py`; `_build_plate` in `factory_dashboard/thread.py` reads the same line for one thread. Threads are archived once their plan is approved, so don't filter on `archived`.
- The cards: `Card` and `_cards` in `factory_dashboard/board.py` (follow how `latest_messages` is read there); the template's `card_link` macro and legend in `factory_dashboard/templates/board.html`.
- The example to follow: the `started` field, its `card-growing` tag and `swatch started` (F154 D3), in the same three files.

## Done when
- A milestone card whose thread has a runner line starting with `BUILT` has `built=True`, whether the thread is archived or not, and whatever messages follow it; a card without one, and every bug, has `built=False`.
- A built card's link has the class `built` and a `card-built` tag "planted to build" in its meta line, before "growing"; other cards have neither.
- `.card.built` shows a 6 px `var(--stripe)` band across its top and `.card-built` is drawn as in the mock-up, with no new token and no status colour; a built card at work keeps its "Working now" head under the stripe.
- The legend under the field has a `swatch built` with "planted to build (striped top: its plan was approved without you)".
- It looks as in the mock-up at 390 px and on a wide screen.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: stopped)
attempts: 3
tokens: 191024
logs: .softfield/var/runs/20261205-135327/f350-01-planted-to-build-on-the-board
```

```yaml
# --- runner ---
result: done
finished_by: lead
```
