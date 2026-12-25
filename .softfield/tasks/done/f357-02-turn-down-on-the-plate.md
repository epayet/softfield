---
id: f357-02-turn-down-on-the-plate
milestone: f357-i-currently-just-ignore-the-ideas
difficulty: 3
depends_on: [f357-01-turn-down-request]
files:
  - factory_dashboard/templates/_partials/idea.html
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_sheet.py
tests:
  - tests/factory_dashboard/test_sheet.py
---

### Goal
A review's idea plate gets "Turn down…" with an optional reason, and a turned-down idea folds to one quiet plate that can still be planted.

### Context
Read `.softfield/cards/f357-i-currently-just-ignore-the-ideas.md` (Done when, D3). The picture to build is `.softfield/cards/f357-mockup/turn-down.html` (Proposed).
- The plate is `factory_dashboard/templates/_partials/idea.html`. `Idea.state` is now `"turned down"` for a turned-down idea, with the reason in `idea.said` (f357-01).
- The fold follows the proposal's "Reject…" `<details>` in `factory_dashboard/templates/proposal.html`. Turn it down posts to `/requests` with `kind` `turn_down`, the idea's `project`, `subject` the idea's id and `value` `{"text": <the idea's text>, "why": ""}`; its `hx-on::config-request` puts the box's words in `why`, as the Plant buttons do for `text` while Edit first is open. Its `hx-on::before-request` puts the plate on its way at once, as the Plant buttons do.
- Follow the browser tests `test_pressing_plant_turns_the_plate_on_its_way_at_once_and_posts_it` and its neighbours in `tests/factory_dashboard/test_sheet.py`, with their `_sheet` and `open_page` helpers.
- CSS goes beside F164's `.idea …` rules in `factory_dashboard/static/dashboard.css`, with the existing tokens only: ink, rules and `--muted`, never `--fail`.

### Done when
- a plantable plate shows "Turn down…" after Edit first; opening it shows a "Why not? (optional)" box and a Turn it down button
- pressing Turn it down stores one `turn_down` request with the box's words as `why` (empty when the box is), and the plate shows on its way at once
- a turned-down plate shows "Turned down", the reason quoted when there is one, the idea's words muted and struck, and its Plant buttons and Edit first inside a "Plant after all…" fold; a planted plate is unchanged
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 431
gate_failures: []
tokens: 15575
```
