---
id: f391-01-top-plate-turns-into-bottom
milestone: f391-the-backlog-for-softfield-is-getting
difficulty: 2
depends_on: [f320-02-top-plate-follows-the-bottom-bars]
agent: developer
files:
  - factory_dashboard/templates/base.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_app.py
---

### Goal
On a page taller than two windows, the floating Top plate says Bottom while the owner is near the top, and a press takes them to the end of the page; past one screen down it is the Top plate again.

### Context
Read `.softfield/cards/f391-the-backlog-for-softfield-is-getting.md` (D1–D5) and build the Proposed in `.softfield/cards/f391-mockup/top-or-bottom.html`: its `.to-top.down` rules are the picture to copy. Its dashed outlines and green notes belong to the mock-up, not the page.
- `factory_dashboard/templates/base.html`: the "Back to top (f320-01)" script before `</body>`. Keep its one passive scroll listener and its two thresholds (past `innerHeight`: Top; below `innerHeight / 2`: Bottom, or hidden on a page no taller than `2 * innerHeight`; in between: unchanged). Run the same update once on load and on resize. Keep `updateBottom` as it is.
- The face is the class `down` on the button plus its label: "Bottom" and `aria-label="Down to the bottom"` with the class, "Top" and `aria-label="Back to the top"` without. One button, one SVG; don't add a second button.
- A press reads the class: with `down`, `scrollTo` `document.documentElement.scrollHeight`; without, `0`. Smooth, or `"auto"` under `prefers-reduced-motion`, as today.
- `factory_dashboard/static/dashboard.css`, the "Back to top button (f320-01)" rules: `.to-top` width 56 → 62 px; add `.to-top.down svg { transform: scaleY(-1); }` and the `.to-top.down::after` rule from the mock-up. Existing tokens only.
- `tests/factory_dashboard/test_app.py`: `test_the_back_to_top_button_hidden_shows_and_hides_again` asserts the plate is hidden at `scrollY` 0 on a 3000 px page; that is now the Bottom face. Rewrite it for D1 and D2, and add the press test beside `test_pressing_back_to_top_brings_scrollY_to_0`. `tests/factory_dashboard/test_board.py`'s `test_at_390_wide_the_plate_and_back_to_top_do_not_overlap` must still pass with the wider plate.

### Done when
- at 390 px and at 1280 px, on a page with `body` 3000 px tall, at `scrollY` 0 the plate is drawn, has class `down`, shows "Bottom" and has `aria-label="Down to the bottom"`
- scrolled past one window height it has no `down`, shows "Top" and has `aria-label="Back to the top"`; scrolled back to just under one window height it still shows Top; back above half a window height it shows Bottom again
- on a page no taller than two windows, the plate is not drawn at `scrollY` 0
- pressing Bottom brings `scrollY + innerHeight` to `scrollHeight` (within 2 px), at once under `prefers-reduced-motion: reduce`; pressing Top still brings `scrollY` to 0
- the plate is at least 44 px each way, and there is no horizontal scroll at 390 px
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 6353
gate_failures: ['task-tests', 'stopped']
tokens: 3303205
```
