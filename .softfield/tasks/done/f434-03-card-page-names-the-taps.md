---
id: f434-03-card-page-names-the-taps
milestone: f434-let-a-card-s-before-and
difficulty: 3
depends_on: [f434-01-tap-before-a-picture]
files:
  - factory_dashboard/card.py
  - factory_dashboard/templates/milestone.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_app.py
---

### Goal
On a card's page, the "Before and after" panel says which taps a picture was taken after, and says when the before was taken without one.

### Context
Read D2, D4 and D7 in `.softfield/cards/f434-let-a-card-s-before-and.md`. In the card's list of pictures (shots.json), an entry of `pages` is a plain address or an address with its taps, such as `/planning, tap "Build", then "Fast lane"`. The function steps in `runner/shots.py` (from f434-01) splits it: call it, don't parse the entry again. A before pictured without a tap has `state` `taken` and a `reason`.

The panel is built by `shots_panel`, `_shot_pictures` and `_shot_href` in `factory_dashboard/card.py` and drawn in `factory_dashboard/templates/milestone.html` (the section with id `shots`). `_shot_pictures` drops the reason of a taken picture today. Follow `test_a_softfield_cards_address_opens_the_dashboards_page_in_a_new_tab` and `test_a_picture_that_failed_shows_its_reason_in_a_dashed_plate` in `tests/factory_dashboard/test_app.py`.

### Done when
- a plate whose entry has taps shows the whole entry, and its link opens the address alone, for a Softfield card and for a project with a `live` address
- a taken picture with a reason shows the picture and the reason in one small line under it, in the panel's muted ink
- a taken picture with no reason shows no such line
- a list of plain addresses draws the panel as today
- the words of an entry and a reason are escaped
- at 390 px, a long entry wraps inside its plate and the page doesn't scroll sideways
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 432
gate_failures: []
tokens: 6912
```
