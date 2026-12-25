---
id: f265-12-a-click-holds-nothing
milestone: f265-the-factory-now-section-in-planning
agent: lead
difficulty: 3
depends_on: [f265-10-fix-selection-holds-live-parts]
files:
  - factory_dashboard/templates/base.html
  - factory_dashboard/templates/_partials/app_row.html
tests:
  - tests/factory_dashboard/test_thread_proposals.py
  - tests/factory_dashboard/test_projects.py
  - tests/factory_dashboard/test_coming.py
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_proposal.py
---

### Goal
A click, or a caret left behind after typing, no longer stops a page's live parts: only text that is really selected holds them, so a reply shows on an open planning page without a reload.

### Context
The owner, 2026-12-24: "if i'm on a planning page and a reply got there, i expect to see it without refreshing". Read "From F430" in the Notes, D5, D9 and D10 in `.softfield/cards/f265-the-factory-now-section-in-planning.md`.
- `window.nothingToLose` in `factory_dashboard/templates/base.html` (`window.liveIdle` calls it) holds on `getSelection()?.rangeCount`. That is 1 for an empty caret too, which a plain click on text leaves. Until f265-09 the check was `String(getSelection())`, empty for a caret.
- The Logs box in `factory_dashboard/templates/_partials/app_row.html` has the same `rangeCount` check in its `hx-trigger`; `test_a_running_row_carries_no_trigger` in `tests/factory_dashboard/test_projects.py` pins the string, so it changes with it.
- The cause was read in the code, not seen in a browser. Test first: write the click test below and see it fail on today's code before changing anything. If it passes there, find what really holds the thread before fixing, and write it in the card's Notes.
- f265-10 added `window.getSelection().removeAllRanges()` to five tests, which hid this: two in `tests/factory_dashboard/test_coming.py`, one each in `tests/factory_dashboard/test_planning.py`, `tests/factory_dashboard/test_proposal.py` and `tests/factory_dashboard/test_thread_proposals.py`.
- Follow `test_the_leads_answer_appears_on_an_open_thread` in `tests/factory_dashboard/test_thread_proposals.py` for the thread tests (`_lead_says`, `POLL`), and `test_selected_text_inside_the_box_holds_its_lines` in `tests/factory_dashboard/test_projects.py` for selecting text. A click may scroll, which holds 2 s by itself: let that pass, so only the caret is tested.

### Done when
- in the browser, on an open thread: after a real mouse click on plain text of the conversation, a lead reply that lands shows in `#conversation` within a poll, with no reload
- the same after words are typed in the reply box, then emptied and the box left, with no call that clears the selection
- with text of the conversation really selected, the reply doesn't show and the selection stays; once a click elsewhere drops the selection, the reply shows within a poll
- in an app's open Logs box, a click on a line doesn't stop its new lines; text selected inside it still does
- one function in `factory_dashboard/templates/base.html` answers "is text really selected, here or inside this element", and both `nothingToLose` and the Logs box call it; no `rangeCount` is left in `factory_dashboard/templates/`
- the five `removeAllRanges()` calls are gone and their tests pass
- the listed `tests:` pass, and the new click tests fail without the change
- all gates pass (see `docs/workflow.md`)
