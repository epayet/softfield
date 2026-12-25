---
id: f435-02-drop-with-a-reason
milestone: f435-when-i-drop-a-memory-update
difficulty: 4
depends_on: [f435-01-suggestions-read-your-drops, f357-02-turn-down-on-the-plate]
agent: lead
files:
  - factory_dashboard/templates/_partials/memory_line.html
  - factory_dashboard/card.py
  - factory_dashboard/static/idea.js
  - factory_dashboard/static/dashboard.css
  - tests/factory_dashboard/test_memory.py
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_thread_messages.py
tests:
  - tests/factory_dashboard/test_memory.py
  - tests/factory_dashboard/test_card.py
  - tests/factory_dashboard/test_thread_messages.py
---

### Goal
On a memory suggestion, "Drop…" opens an optional "Why not?" box, and the dropped plate shows the reason.

### Context
Read `.softfield/cards/f435-when-i-drop-a-memory-update.md`, D1 and D5. The picture to build is `.softfield/cards/f435-mockup/drop-with-why.html` (Proposed).
- The plate is `factory_dashboard/templates/_partials/memory_line.html`, drawn by `memory_plate` in `factory_dashboard/card.py` for all four pages.
- Follow "Turn down…" in `factory_dashboard/templates/_partials/idea.html` (f357-02): the same fold, words and CSS classes. The code that puts the box's words in the value's `why` is written once and used by both plates.
- The reason of a drop, open or done, is `drop_reason` in `runner/memory.py` (f435-01).
- Edit hides what is marked `data-view` (`memoryEditing` in `factory_dashboard/static/idea.js`): the fold is hidden with the rest. `ideaOnItsWay` removes the buttons at the press and shows the plate's `.way` line, which today says "written at the runner's next pick", wrong for a drop.
- Tests that look for a button named Drop change to the fold and "Drop it", and keep what they prove: `test_a_dropped_line_holds_nothing`, `test_edit_opens_the_change_plates_new_line_and_cancel_leaves_it_as_it_was` (its "Drop isn't visible" would pass for nothing) and `test_after_sending_ask_the_lead_shows_asked_with_thread_link` in `tests/factory_dashboard/test_memory.py`; `test_a_memory_plates_buttons_read_exactly_its_verb` and its neighbours in `tests/factory_dashboard/test_card.py`; line 844 of `tests/factory_dashboard/test_thread_messages.py`.

### Done when
- a waiting and a refused plate, a Forget's too, show "Drop…" last; it opens a "Why not? (optional)" box and Drop it
- Drop it posts one `remember` request with `keep` false, the same subject, verb, scope, text and old as today, and `why`: the box's words trimmed, `""` when empty
- at the press the plate is on its way and says "On its way · dropped at the runner's next pick", with the reason in quotes when there is one; a reload before the pick shows the same
- a kept line's "On its way" words don't change
- once dropped, the plate on a review, a thread and a weekly report has a grey edge, its words muted and struck, and "Dropped" with the reason in quotes when there is one; the Memory page no longer lists it
- a reason with `<b>` or a quote mark in it shows as typed
- at 390 px wide the open box and Drop it fit the plate with no sideways scroll, measured in the browser
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
