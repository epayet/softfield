---
id: f404-01-sending-rule-one-function
milestone: f404-the-board-s-send-and-the
difficulty: 3
agent: lead
refactor: true
depends_on: []
files:
  - factory_dashboard/templates/base.html
tests:
  - tests/factory_dashboard/test_planning.py
  - tests/factory_dashboard/test_thread.py
area: factory
---

## Goal
F98's "a pressed button shows it is sending" rule becomes one function pair, `window.Sending`, that the htmx listeners call, so a script that posts with `fetch` can call it too. Nothing changes on any page.

## Context
- Plan and decision D1: `.softfield/cards/f404-the-board-s-send-and-the.md`.
- The rule today: the two listeners after "A button that asks the runner shows it is sending" in `factory_dashboard/templates/base.html` (`htmx:before-request`, `htmx:afterRequest`); F98 D1 in `.softfield/cards/f98-if-i-have-slow-internet-and.md`.
- `window.Sending` goes in base.html's head script (the inline one before `</head>`, which runs before any page script), so `factory_dashboard/static/order.js` can call it in f404-02: `start(button, {status, others, boxes, kept})` does what `htmx:before-request` does to the button, the other buttons, the text boxes and the status, and returns a handle; `end(handle, ok)` does what `htmx:afterRequest` does; `limit()` is `window.sendingTimeout || 30000`.
- The failure sentences sit together in `Sending`; `kept` picks one: `"note"` gives today's "Didn't hear back from the factory. Your note is still here: press again, it won't be planted twice.", `"moves"` gives "Didn't hear back from the factory. Your moves are kept: press again, they won't be sent twice." (used from f404-02), none gives "Didn't hear back from the factory: press again.".
- What stays in the htmx listeners: choosing the button and the form's fields, the "left to its page" checks, passing `kept: "note"` when the form has a text box, keeping the handle by the xhr and setting `xhr.timeout = Sending.limit()`.
- Browser tests of the rule: the F98 section of `tests/factory_dashboard/test_planning.py` and the drop-seed test in `tests/factory_dashboard/test_thread.py`.

## Done when
- `window.Sending.start`, `end` and `limit` exist on every dashboard page before any page script runs; the htmx listeners call them and hold no copy of the rule (the class, the label swap, the "Sending to the factory…" line, the failure sentences).
- Plant, Save, Cancel it, Remove and the other F98 buttons behave exactly as before.
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)
