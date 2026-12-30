---
id: f473-02-look-tests-measure-the-page
milestone: f473-clean-ups-from-reviews-18
agent: developer
difficulty: 4
depends_on: []
tests_only: true
files:
  - tests/factory_dashboard/test_dashboard.py
tests:
  - tests/factory_dashboard/test_dashboard.py
---

### Goal
The tests of the plates, tags, meters and buttons measure what the browser draws, in place of searching the stylesheet's text.

### Context
D2 in `.softfield/cards/f473-clean-ups-from-reviews-18.md`. A rule can be in the stylesheet and be overridden, and today's tests still pass.
- These 17 go from `tests/factory_dashboard/test_dashboard.py`: `test_the_new_tokens_exist_in_dark_root`, `test_the_new_tokens_resolve_in_dark_root`, `test_the_new_tokens_exist_in_light_root`, `test_panel_has_position_relative_and_corner_ticks`, `test_panel_with_h2_has_plate_header`, `test_panel_needs_has_yellow_plate`, `test_panel_needs_stripe_uses_hazard_ink`, `test_panel_removes_top_padding_only_when_h2_first`, `test_about_uses_tick_token`, `test_aside_uses_tick_token`, `test_about_stripe_uses_stripe_token`, `test_about_and_aside_place_their_own_ticks`, `test_btn_go_has_clip_path_notch`, `test_btn_has_44px_min_height`, `test_btn_go_disabled_is_muted`, `test_pill_is_square_with_square_lamp`, `test_meter_has_slot_styling`.
- The three that already open a page (`test_panel_with_h2_shows_plate_in_dark`, `test_panel_with_h2_shows_plate_in_light`, `test_needs_you_panel_shows_yellow_plate`) are folded into the new ones.
- Every other test stays as it is, and so do `_resolve_tokens` and `_hex_to_rgb`: `tests/factory_dashboard/test_base.py` imports them.
- Follow `def test_the_projects_send_order_button_carries_btn_and_go` in the same file: `getComputedStyle` read once, compared with `token_colour`. The second argument `'::before'` or `'::after'` reads a tick, a stripe or a lamp.
- Pages that draw each part, with their fixtures in `tests/factory_dashboard/conftest.py`: panels and "Needs you", `client` at `/`; `#about`, `milestone_detail_with_scores_client` at `/milestones/f10`; `#aside`, `later_client` at `/tickets/f1-99-later`; a passed job's tag, `client` at `/jobs`; a running ticket's tag, `client` at `/tickets/f1-04-live`; a "Needs you" tag, `client` at `/`; a meter, `allowance_client` at `/` in `#allowance`.
- **Compare colours with `token_colour`, never a typed `rgb(…)`.**

### Done when
- a panel with a header, in the dark and the light theme: the header is filled with `--plate`, has a 1 px solid `--rule` line under it and a striped `::after` with a height, and starts at the panel's top edge; the panel's two ticks are in `--tick`, at its top left and bottom right
- "Needs you": its header is filled with `--hazard`, its words are `--hazard-ink`, and its stripe is not the other panels' stripe
- `#about` has its ticks at the top left and bottom right, and a striped header; `#aside` has them at the bottom left and bottom right; all in `--tick`
- a tag is square, in capitals and the mono font, with a square lamp of equal width and height; the lamp is `--good` on a passed job, `--a1` on a running ticket and `--warn` on "Needs you"
- a meter has a 1 px solid `--rule` edge and a `--floor` ground, and its fill sits 1 px inside it
- the "Send new order" test also checks the button's cut corner (a `clip-path` that is a polygon) and its height of at least 44 px
- none of the 20 tests named above is left, and no new test reads `dashboard.css` as text
- each new test is seen to fail once with its rule overridden at the end of `factory_dashboard/static/dashboard.css`, a change undone before the commit
- the file is shorter than before
- the listed `tests:` pass, with no change outside `tests/`
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
