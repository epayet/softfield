---
id: f450-01-note-box-above-the-keyboard
milestone: f450-the-send-back-with-a-note
difficulty: 3
depends_on: []
files:
  - factory_dashboard/static/dashboard.css
  - factory_dashboard/templates/proposal.html
tests:
  - tests/factory_dashboard/test_proposal.py
---

### Goal
On a phone, the whole-proposal note can be written and sent with every button reachable.

### Context
- Decision D1 in `.softfield/cards/f450-the-send-back-with-a-note.md`; the picture is `.softfield/cards/f450-mockup/approve-with-note.html` (Proposed, "Phone"). Its new "Approve with" button is another ticket's.
- `factory_dashboard/static/dashboard.css`, the phone `@media` block at lines 1045–1081: `.dock` is sticky at the bottom, and `.action-buttons` has `overflow: hidden` and wraps only while the note or a fold is open.
- The pattern to follow is in the same block: `.proposal-page .dock:has(#add-note)` leaves sticky with `position: relative` (the panel's corner ticks hang on it).
- `factory_dashboard/templates/proposal.html`, the `#note-btn` click handler (about line 389): it opens the box and focuses it. **Keep the focus inside the tap:** a later focus raises no keyboard on some phones.
- Reproduce first: write the tests below and see them fail. A test browser has no keyboard, so they check where the dock sits.
- Follow `test_on_a_phone_the_note_box_shows_its_label_and_its_font_is_at_least_16px` in `tests/factory_dashboard/test_proposal.py`.

### Done when
- At 390 px, tapping Note… puts the dock in the page after the key points: its top is at or below the bottom of `#key-points`, and its computed position isn't sticky. The box has the focus and is inside the window.
- With the window made 390 by 420 and three lines typed, `#send-back` can be scrolled fully inside the window.
- Tapping Note again folds the box, and the dock is stuck to the bottom of the window as before.
- At 390 px with two comments and a folded note, every visible button of `.action-buttons` lies fully inside it, and the page doesn't scroll sideways.
- With no comment and no note, the closed dock is still one row at 390 px.
- At 1280 px nothing changes.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 1
duration_s: 3147
gate_failures: []
tokens: 3401873
```
