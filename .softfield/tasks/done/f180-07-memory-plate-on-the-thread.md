---
id: f180-07-memory-plate-on-the-thread
milestone: f180-how-does-one-mould-their-taste
difficulty: 3
depends_on: [f180-03-reviews-and-replies-suggest, f180-04-memory-plate-on-the-review]
files:
  - factory_dashboard/thread.py
  - factory_dashboard/templates/thread.html
  - tests/factory_dashboard/test_thread.py
tests:
  - tests/factory_dashboard/test_thread.py
---

### Goal
On a card's thread, a lead reply's point whose outcome is `remember` shows its line as the memory plate, with Keep and Drop, inside that point.

### Context
The picture is the memory plate in the Proposed of `.softfield/cards/f180-mockup/memory.html`. Read `.softfield/cards/f180-how-does-one-mould-their-taste.md` D5 and D6.
- The plate is f180-04's factory_dashboard/templates/_partials/memory_line.html and its Python helper in `factory_dashboard/milestones.py` (f180-04). Call that helper and draw nothing new.
- `factory_dashboard/thread.py` already draws a review's idea plates with `idea_plate`: follow that call. The point's line is in its `action`, and its id is `<thread>/m<message id>/r<n>` (D1).
- Assert what a button posts, not only that it exists: `_posts` in `tests/factory_dashboard/test_planning.py` shows how.

### Done when
- a reply with a `remember` point shows the plate inside that point, with Keep and Drop posting kind `remember` and the point's id
- a point with any other outcome looks as it does today
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 1355
gate_failures: []
tokens: 3893566
```
