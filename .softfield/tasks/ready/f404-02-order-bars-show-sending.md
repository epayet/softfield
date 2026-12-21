---
id: f404-02-order-bars-show-sending
milestone: f404-the-board-s-send-and-the
difficulty: 4
agent: lead
depends_on: [f404-01-sending-rule-one-function]
files:
  - factory_dashboard/static/order.js
  - factory_dashboard/static/board.js
  - factory_dashboard/static/projects.js
  - factory_dashboard/templates/board.html
  - factory_dashboard/templates/projects.html
tests:
  - tests/factory_dashboard/test_board.py
  - tests/factory_dashboard/test_projects.py
area: factory
---

## Goal
The board's and the Projects page's "Send new order" show they are sending, give up after 30 s and say "press again" in red, through `window.Sending` (f404-01), like every other button that asks the runner.

## Context
- Plan and decisions D2, D3: `.softfield/cards/f404-the-board-s-send-and-the.md`. The picture to build: `.softfield/cards/f404-mockup/order-send.html` (Proposed).
- `window.Sending` (`start`, `end`, `limit`, the `kept` words) is in `factory_dashboard/templates/base.html` since f404-01.
- `Order.send` in `factory_dashboard/static/order.js` is a bare `fetch` with no limit. D2: it takes a fifth argument `press` = `{button, status, others, kept}` and then calls `Sending.start` / `end` around the request; every call aborts after `Sending.limit()` (an `AbortController`), press or not, and returns `false` then.
- The two Sends: `[data-order="send"]` in `factory_dashboard/static/board.js` and in `factory_dashboard/static/projects.js`, each writing "Sending…" and "Not sent: the dashboard didn't take it. Your moves are kept; try again." itself today; the bars are in `factory_dashboard/templates/board.html` and `factory_dashboard/templates/projects.html`.
- The board's Set aside (also `Order.send`, in board.js) shows its own press: it passes no `press` and only gains the limit.
- The server already takes the same reorder within 60 s once (F98 D2), so "they won't be sent twice" is true; nothing changes server side.
- Tests: `test_a_refused_send_keeps_the_moves_and_a_second_press_sends_them` in `tests/factory_dashboard/test_board.py` pins today's refusal words; the F98 tests in `tests/factory_dashboard/test_planning.py` show how to hold a request (`press_and_hold`) and shorten the limit (`window.sendingTimeout`).

## Done when
- Pressed, either Send reads "Sending…" with the `sending` class (F98's belt and dashed edge), disabled; the bar's line says "Sending to the factory…"; Cancel is disabled; a drag or a ⋯ move does nothing until the answer.
- On an error status, a lost connection or no answer within the limit, the Send comes back enabled as "Send new order", Cancel comes back, the moves are still shown as moved, and the line says "Didn't hear back from the factory. Your moves are kept: press again, they won't be sent twice." in `--fail`; a second press sends them.
- On a good answer each page goes on as today (the board shows the order on its way; the Projects page follows it).
- The board's Set aside with no answer within the limit says "Set aside · not sent, try again".
- board.js and projects.js no longer write "Sending…" or "Not sent: the dashboard didn't take it…".
- Both pages are tested for the three failures (error, lost, timeout) and the held press.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
