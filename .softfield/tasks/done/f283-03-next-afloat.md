---
id: f283-03-next-afloat
milestone: f283-the-current-planning-search-reloads-the
difficulty: 2
depends_on: []
files:
  - factory_dashboard/static/board.js
  - factory_dashboard/templates/board.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_board.py
---

### Goal
While the board's Find box holds text and has scrolled out of sight, a small plate at the bottom of the screen keeps ‹, Next › and × in reach, so the owner can go from one lit card to the next without scrolling back up.

### Context
Read D3 and D5 in `.softfield/cards/f283-the-current-planning-search-reloads-the.md`. The picture to build is `.softfield/cards/f283-mockup/find-afloat.html`, Proposed.
- `factory_dashboard/static/board.js`, the Find part (`box`, `found`, `tally`, `light`, the `next` listener and `at`): the plate's Next › does what the box's Next › does, from the same `at`; ‹ goes to the lit card before `at`, round to the last. Make the step a function both use. `tally` also writes the plate's "N of M lit" (N the card `at` names, or "–" before any step) and what was typed.
- The plate shows only while `words` isn't empty and `#board-filter` is out of the viewport (an `IntersectionObserver` on the form), and hides at once when × clears the box, the light and the plate (the way Esc does).
- `factory_dashboard/templates/board.html`: the plate's markup, hidden, after the field; its buttons are real `<button>`s with labels for ‹ and ×.
- `factory_dashboard/static/dashboard.css`, next to the `.found` rules: fixed at the bottom left, clear of `.to-top`'s corner (see "Back to top button (f320-01)"), lifted above `.order-bar` while it shows (`body.has-order-bar`, or `footOf()` in `board.js`), with `--lit`, the plate's notch and shadow as drawn. Every button at least 44 px.
- Follow the Next › browser tests f283-02 added in `tests/factory_dashboard/test_board.py`.

### Done when
- in the browser: with "top bar" typed and the page scrolled so the form is out of view, the plate shows; scrolled back up, it hides; with the box empty it never shows
- the plate's Next › and ‹ bring the next and previous lit cards into view in turn, round at both ends, and the plate reads "2 of 4 lit" on the second of four; the box's Next › then goes on from the same card
- × clears the box, the light, the plots' tags and the plate
- at 390 px wide the plate and Back to top don't overlap, and with moves not sent the plate sits above the Send new order bar
- the listed `tests:` pass, and the new ones fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 437
gate_failures: ['task-tests', 'stopped']
tokens: 8447
```
