---
id: f448-02-send-the-reason-to-the-lead
milestone: f448-when-the-runner-refuses-a-press
difficulty: 3
depends_on: [f448-01-refused-press-on-its-page]
files:
  - factory_dashboard/templates/proposal.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_proposal.py
---

### Goal
One tap on a refused proposal's plate sends the runner's reason to the lead, who fixes the proposal.

### Context
- Decision D5 in `.softfield/cards/f448-when-the-runner-refuses-a-press.md`; the picture is `.softfield/cards/f448-mockup/didnt-go-through.html` (Proposed, "The proposal's page").
- Follow `#refresh-button` in `factory_dashboard/templates/proposal.html`: the same `send_back` request with a text and no comments, and the same way of showing it on its way.
- `clash` in that template is set when the plan's branch clashes with main; Refresh against main is the fix for that one.

### Done when
- the plate has a "Send the reason to the lead" button and says "Press again, or let the lead fix it."
- pressing it stores one `send_back` for this proposal whose text is "<press> didn't go through. The runner said: <reason>" and then "Fix it and propose it again.", with no comments
- a reason with quotes, `<` or a line break arrives as the runner wrote it
- the page shows it on its way at once, and "Sent back" after a reload
- when the page says the plan clashes with main, the plate has no such button and says "Press again."
- the button is at least 44 px high at 390 px wide
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
