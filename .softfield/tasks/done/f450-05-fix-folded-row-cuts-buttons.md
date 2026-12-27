---
id: f450-05-fix-folded-row-cuts-buttons
milestone: f450-the-send-back-with-a-note
difficulty: 3
depends_on: []
files:
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_proposal.py
finding: f450-01-note-box-above-the-keyboard
---

### Goal
On a phone, no button of a proposal's dock is cut off when the note box is folded, whatever Send back's label.

### Context
- Decision D1 in `.softfield/cards/f450-the-send-back-with-a-note.md`: `.action-buttons` may wrap whenever its buttons don't fit. f450-01 didn't do this part.
- `factory_dashboard/static/dashboard.css`, the phone `@media` block: `.action-buttons` has `overflow: hidden` and wraps only while the note or a fold is open. So a folded note with two comments ("Send 2 changes and a note back", Note, Reject…) is cut at the right. `overflow: hidden` also hides it from a `scrollWidth` check: measure each button against the `.action-buttons` box.
- `tests/factory_dashboard/test_proposal.py`, `test_two_comments_folded_note_every_button_inside_at_390` writes one comment and no note, so it never draws that label. Make it do what its name says: two comments and a note, then Note… again to fold. On a phone one point shows at a time; `.deck-arrows` moves to the next.
- Two tests beside it check less than they say; tighten them: `test_on_a_phone_tapping_note_puts_dock_after_key_points` never asserts the focus and accepts a box 100 px below the window; `test_no_comment_no_note_closed_dock_is_one_row_at_390` accepts two rows.

### Done when
- At 390 px with two comments and a folded note, Send back reads "Send 2 changes and a note back" and every visible button of `.action-buttons` lies fully inside that box.
- With no comment and no note, the visible buttons of the closed dock share one row at 390 px.
- After tapping Note… at 390 px, the box has the focus and lies wholly inside the window.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 7834
gate_failures: ['task-tests', 'task-tests']
tokens: 4714459
```
