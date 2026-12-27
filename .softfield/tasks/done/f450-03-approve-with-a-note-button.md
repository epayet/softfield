---
id: f450-03-approve-with-a-note-button
milestone: f450-the-send-back-with-a-note
difficulty: 5
depends_on: [f450-01-note-box-above-the-keyboard, f450-02-approve-with-a-note-in-the-runner, f450-04-pages-say-approved-with-your-note, f450-05-fix-folded-row-cuts-buttons]
files:
  - factory_dashboard/templates/proposal.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_proposal.py
---

### Goal
A plan with comments or a note can be approved with them, beside Send back.

### Context
- Decision D5 in `.softfield/cards/f450-the-send-back-with-a-note.md`; the picture is `.softfield/cards/f450-mockup/approve-with-note.html` (Proposed). Copy its words.
- `factory_dashboard/templates/proposal.html`: `#send-back` posts the comments and the note in its `hx-vals`; the script's `update()` swaps it with `#primary` and writes its label; its `htmx:afterRequest` handler clears the tab's kept words and reloads the page.
- The new button, `#approve-noted`, posts the same `send_back` request with `approve: true` added to the JSON in `value`. **Build that value in one script function both buttons call,** and share the `htmx:afterRequest` handler.
- `#approval` is redrawn by its poll while the card's ADR waits (F210 D7), and `update()` runs after it: the button must follow `#approve-plan`'s disabled state then too.
- The line saying why Approve plan is disabled ("Accept the card's ADR first: …") is inside `#primary`, which `update()` hides once there is a comment or a note.
- Already merged: on a phone `.action-buttons` always wraps (f450-05), and the reloaded page draws `#sent` as "Approved with …" for a request with `approve: true` (f450-04). Neither needs a change here.
- `test_two_comments_folded_note_every_button_inside_at_390` in `tests/factory_dashboard/test_proposal.py` reads the long label from `#send-back`: it moves to the new button. Its check that each button is inside `.action-buttons` stays.
- Tests on a plan's page that expect "send 2 changes back" or "send a note back" now find that count in the new button's label, and "send back" in `#send-back`. Change those labels only, and keep their other assertions.

### Done when
- On a plan, a mock-up and a replan page, the button reads "Approve with a note", "Approve with 1 change", "Approve with 2 changes" or "Approve with 2 changes and a note", in Approve plan's place, with a plain "Send back" after it. A picked option that isn't the lead's counts as a change.
- With no comment and no note, the page is as today.
- Pressing it posts one `send_back` on the proposal whose value holds the comments, the trimmed note and `"approve": true`. Send back's value has no `approve`.
- After a successful press nothing waits in the tab; a failed one keeps the words.
- After a successful press the reloaded page says "Approved with a note" in `#sent`, not "Sent back".
- On a computer, the mock-up's line "The lead works it into the plan, then its tickets are queued. It won't ask you again unless it needs you." shows under the button; on a phone it doesn't.
- While the card's ADR waits, the button is disabled with "Accept the card's ADR first: the plan builds on it." visible, and it wakes when Approve plan does. Send back stays enabled.
- An ADR, a merge and a seed page have no `#approve-noted` and keep today's labels.
- At 390 px the button has a row of its own, every button is inside the page, and `layout_problems` finds nothing.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
attempts: 3
duration_s: 6392
gate_failures: ['task-tests', 'stopped']
tokens: 10319076
```
