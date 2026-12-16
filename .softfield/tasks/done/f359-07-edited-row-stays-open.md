---
id: f359-07-edited-row-stays-open
milestone: f359-i-can-only-edit-ideas-i
agent: lead
difficulty: 2
files:
  - factory_dashboard/templates/planning.html
  - tests/factory_dashboard/test_coming.py
tests:
  - tests/factory_dashboard/test_coming.py
---

### Goal
A waiting plant with an edit on its way stays open while the owner edits it: the 5-second status poll no longer redraws Coming seeds, folding the row and wiping what they typed.

### Context
The owner, 2026-12-08: "the box keeps collapsing back when i click it, even with my cursor in it". The cause, in `factory_dashboard/templates/planning.html`:
- since f359-05, a plant with an edit on its way carries the request status partial (`factory_dashboard/templates/_partials/request.html`) inside its `<details class="waiting-plant">`. That `<p class="request">` polls `GET /requests/<id>` every 5 s, and unlike the page's own polls it doesn't wait for `window.liveIdle()`.
- the page's `htmx:afterRequest` listener (the F14 block, `event.detail.elt.closest(".waiting-plant")`) redraws the whole Coming section for any successful request from inside a waiting plant. It was written for Save and Cancel it, but it fires on every status poll too, so every 5 s Coming is swapped (`outerHTML`): the row comes back folded and the box loses the owner's words.

What to change:
- the listener redraws Coming only after a POST (Save or Cancel it), never after the status poll's GET (`event.detail.requestConfig.verb`).
- the status poll's own swap of its `<p>` stays as it is, and so do the `#live-desk-coming` poll and `liveIdle`.

Test with the page clock, as `test_the_desk_poll_moves_an_answered_seed_to_the_answers` in `tests/factory_dashboard/test_planning.py` does (`page.clock.install()`, `poll` in `tests/factory_dashboard/conftest.py`), starting from `test_save_posts_a_change_and_the_row_shows_it_at_once` in `tests/factory_dashboard/test_coming.py`.

### Done when
- in a browser test, with an edit on its way: the owner opens the row, types in its box, the clock runs past three 5-second polls, and the row is still open with the typed words
- Save and Cancel it on a waiting plant still redraw Coming at once, as the existing tests in `tests/factory_dashboard/test_coming.py` check
- the listed `tests:` pass, and the new test fails without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
