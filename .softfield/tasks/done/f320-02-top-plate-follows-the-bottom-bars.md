---
id: f320-02-top-plate-follows-the-bottom-bars
milestone: f320-a-back-to-top-button-in
agent: lead
difficulty: 1
depends_on: []
finding: f320-a-back-to-top-button-in-F1
files:
  - factory_dashboard/templates/base.html
  - tests/factory_dashboard/test_app.py
  - .softfield/developer.md
tests:
  - tests/factory_dashboard/test_app.py
---

### Goal
Land the finished work of f320-02 from commit `79614d42` onto this ticket's branch, caught up with main, so the Top plate rises above the board's order bar the moment it shows and is never pushed off the screen by a dock or card sheet that isn't pinned to the bottom of the window.

### Context
The work is done: the escalation of 2026-12-02 finished it and saw every gate pass, then wrote its decision file in the new run's folder instead of the ticket's logs folder, so the runner found no decision and blocked it (the cause is F331's `f331-01-resumed-jobs-keep-their-paths`). A lead ticket starts from main, which resets `task/f320-02-top-plate-follows-the-bottom-bars`, so the work comes across by hand from the commit:
- `git diff main...79614d42` is the whole change (3 files, about 140 lines); `git show 79614d42:<path>` gives each file as finished. Apply it with your edit tool, keeping whatever main has changed in those files since.
- `factory_dashboard/templates/base.html`: the Top plate's `updateBottom` counts `#order-bar`, `.dock` and `#crate-card` only when their box reaches the bottom of the window (`rect.top < innerHeight && rect.bottom >= innerHeight - 1`), and runs on scroll, resize and a `ResizeObserver` on the three.
- `tests/factory_dashboard/test_app.py`: the order-bar test shows the bar with no scroll after it; the two thread tests at 1280 px and 390 px open the page with `open_page`. The phone one puts a tall spacer just before the `.dock` inside `#conversation`, since a sticky element sticks only inside its parent's box. Don't move `factory_dashboard/templates/thread.html`'s markup to make it stick.
- `.softfield/developer.md`: the sentence the escalation added at the end of note 8, on `position: sticky` and this test.

### Done when
- `git diff main` on this branch matches `79614d42`'s change, adjusted only where main moved since
- on the board at 390 px, scrolled past one window height, showing `#order-bar` with no scroll after it puts the plate's box above the bar's top; hiding it brings the plate back to 16 px from the bottom
- at 1280 px on a thread long enough to scroll its `.dock` above the window, the plate's box is inside the window, 16 px from the bottom; at 390 px with the dock stuck at the bottom, the plate ends above the dock's top
- the listed `tests:` pass, and the three new tests fail on main's `base.html`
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

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
