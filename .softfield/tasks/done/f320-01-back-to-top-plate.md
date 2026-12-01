---
id: f320-01-back-to-top-plate
milestone: f320-a-back-to-top-button-in
difficulty: 2
depends_on: []
agent: developer
files:
  - factory_dashboard/templates/base.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_app.py
---

### Goal
Every dashboard page shows a floating Top plate at the bottom right once the owner is more than a screen down, and a press takes them back to the top.

### Context
Read `.softfield/cards/f320-a-back-to-top-button-in.md` (D1–D5) and build the bolder Proposed in `.softfield/cards/f320-mockup/back-to-top.html`: its `.to-top` rules and the button's SVG are the picture to copy. Its dashed outlines and green notes belong to the mock-up, not the page.
- `factory_dashboard/templates/base.html`: the button goes once, before `</body>`, hidden at first. Its script follows the f42-02 top bar script in the same file's `<script>`: one passive scroll listener, no timer.
- To sit above what covers the bottom of the screen (D4), measure it on scroll and on resize: `#order-bar` when not `hidden`, `.dock` when it is stuck at the bottom of the window, `#crate-card` when shown. Set the button's `bottom` from the tallest, plus 12 px.
- `factory_dashboard/static/dashboard.css`: the `.to-top` rules from the mock-up, `position: fixed`, `z-index` above `.order-bar`'s, with `env(safe-area-inset-bottom)` and `env(safe-area-inset-right)` added to its offsets; `body:has(.map-page) .to-top { display: none; }`. Existing tokens only.
- Test like `test_phone_top_bar_steps_aside_on_scroll` in `tests/factory_dashboard/test_app.py`.

### Done when
- at 390 px and at 1280 px, on a page taller than two windows, the button is hidden at `scrollY` 0, shows past one window height, and hides again when scrolled back above it
- pressing it brings `scrollY` to 0
- on the board with the order bar shown, the button's box ends above the order bar's top
- under `prefers-reduced-motion: reduce` the scroll is instant
- the button is a `<button>` with `aria-label="Back to the top"`, at least 44 px each way, and shows the word "Top"
- no horizontal scroll at 390 px
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 4169
gate_failures: []
tokens: 4149829
```
