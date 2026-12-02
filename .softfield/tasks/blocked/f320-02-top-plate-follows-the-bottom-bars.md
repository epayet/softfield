---
id: f320-02-top-plate-follows-the-bottom-bars
milestone: f320-a-back-to-top-button-in
difficulty: 2
depends_on: []
agent: developer
finding: f320-a-back-to-top-button-in-F1
files:
  - factory_dashboard/templates/base.html
tests:
  - tests/factory_dashboard/test_app.py
---

### Goal
The Top plate rises above the board's order bar the moment it shows, and is never pushed off the screen or up the page by a dock or card sheet that isn't pinned to the bottom of the window.

### Context
In `factory_dashboard/templates/base.html`, the f320-01 script's `updateBottom()` has two faults:
- It runs only on scroll and resize. On the board, dragging a card shows `#order-bar` without a scroll, so the plate keeps its place and covers the bar's "Send new order" button (D4: it never covers a button).
- It counts `.dock` and `#crate-card` wherever they are. Both are in the page's flow on a computer (the dock's `position: sticky` is phone only, and `#crate-card` is a bottom sheet only below 640 px), and the phone dock stops being stuck once "Earlier in this thread" scrolls up. When one sits mid-window the plate jumps to above it; once it has scrolled above the window, `innerHeight - top` is more than the window's height and the plate goes off the top of the screen.

The fix, in the same script:
- Count an element only when its box reaches the bottom of the window: `rect.top < innerHeight && rect.bottom >= innerHeight - 1`. The fixed order bar and the phone sheet pass; an element in the flow passes only when it happens to end exactly there, which is harmless.
- Run `updateBottom` when one of the three elements shows, hides or changes size: one `ResizeObserver` on those that exist (an element going from `hidden` to shown changes size). Keep the scroll and resize listeners.
- Drop `el.style.display === "none"` from the skip test: a box of no size never reaches the bottom.

In `tests/factory_dashboard/test_app.py`, `test_on_the_board_the_button_ends_above_the_order_bar` today scrolls twice after showing the bar, which hides the first fault: show the bar after scrolling, with no scroll after it, and wait for the plate to move (`wait_for_function`). Open pages with `open_page(page, client, path)` from `tests/factory_dashboard/conftest.py`, a thread at `/planning/<card key>`; look in `tests/factory_dashboard/test_planning.py` for a fixture that writes a thread.

### Done when
- on the board at 390 px, scrolled past one window height, showing `#order-bar` with no scroll after it puts the plate's box above the bar's top; hiding the bar again brings the plate back to 16 px from the bottom
- at 1280 px on a thread long enough to scroll its `.dock` above the window, the plate's box is inside the window, 16 px from the bottom
- at 390 px on the same thread, scrolled so that the dock is stuck at the bottom, the plate's box ends above the dock's top
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: escalated
reason: gates failed 3x (last: task-tests)
attempts: 3
tokens: 16980
logs: .softfield/var/runs/20261201-081634/f320-02-top-plate-follows-the-bottom-bars
```

```yaml
# --- runner ---
result: blocked
reason: the escalation answered nothing on task/f320-02-top-plate-follows-the-bottom-bars, not finish on task/f320-02-top-plate-follows-the-bottom-bars; its work is on task/f320-02-top-plate-follows-the-bottom-bars
```
