# Milestone F404: The order bars' Send gets F98's sending look, 30 s limit and press-again words

> **State:** ready · **Area:** factory · **Origin:** review · **From:** F98 · **Edited:** no
> Planted by the owner on 2026-12-19.

## Notes
The board's Send and the Projects page's order post with `fetch` and only say "Sending…": give them the same belt, the 30 s limit and the red "press again" words the other buttons got in F98, from the same rule. From F98's review.

## Plan (lead, 2026-12-21)
- **What the code does now:** F98's rule is one pair of htmx listeners in `factory_dashboard/templates/base.html` (`htmx:before-request` / `htmx:afterRequest`, for a POST to `/requests`): the `sending` class, the `data-sending` word, the 30 s `xhr.timeout` (`window.sendingTimeout` in tests), "Sending to the factory…" in an empty target, and the red words on failure. The board's Send (`factory_dashboard/static/board.js`, `[data-order="send"]`) and the Projects page's (`factory_dashboard/static/projects.js`) post with `Order.send` in `factory_dashboard/static/order.js`, a bare `fetch` with no limit: they only disable the button and write "Sending…"; with no answer they wait for ever; Cancel and the drags stay live meanwhile; a refusal says "Not sent: the dashboard didn't take it. Your moves are kept; try again." (pinned in `tests/factory_dashboard/test_board.py`).
- **Ruled out: turning the bars into htmx posts** (`htmx.ajax`): the value is built in the script, the answer would be swapped into the page, and it ties the bars to htmx's event details. One small function both paths call is plainer.
- **The server needs nothing:** F98 D2 (`SAME_PRESS` in `factory_dashboard/requests.py`) already takes the same reorder within 60 s once, whoever posts it, so "they won't be sent twice" is true.
- **The board's Set aside** (⋯ menu, also `Order.send`) already shows its own press ("Set aside · on its way"), which F98 D1 leaves to its page; it gets only the 30 s limit, for free, since the limit lives in `Order.send`.
- Mock-up: `.softfield/cards/f404-mockup/order-send.html`.
- Tickets: `f404-01-sending-rule-one-function` (lead, refactor), then `f404-02-order-bars-show-sending` (lead). Both lead: one script shared by every page, tested only in the browser, which F98's review said goes to Claude.

## Decisions
- **D1: the rule is one function pair,** `window.Sending.start(button, {status, others, boxes, kept})` returning a handle and `window.Sending.end(handle, ok)`, plus `window.Sending.limit()` (`window.sendingTimeout || 30000`), in base.html's head script, so every later script can call it. The htmx listeners become callers of it, with today's behaviour unchanged. Builds on F98 D1; makes the copied "Sending…" and "Not sent…" code in board.js and projects.js removable, and f404-02 removes it.
- **D2: `Order.send` takes the button.** `Order.send(kind, project, value, more, press)`, where `press` is `{button, status, others, kept}`; with it, `Order.send` calls `Sending.start` / `end`. Every `Order.send` aborts after `Sending.limit()` (an `AbortController`), press or not, and returns `false` then, as for a refusal.
- **D3: the bars.** Send gets `data-sending="Sending…"`; the bar's line is emptied at the press so the rule writes "Sending to the factory…"; Cancel is held. While the order is on its way the drags and the ⋯ moves do nothing (as F98 makes a note's box read-only: what is sent is what is shown). On failure: "Didn't hear back from the factory. Your moves are kept: press again, they won't be sent twice." in `--fail`. The three failure sentences sit together in `Sending` and `kept` picks one: `"note"` (F98's sentence, which the htmx listener passes when the form has a text box), `"moves"` (this one), or none ("Didn't hear back from the factory: press again."). On success each page goes on as today.

## Before and after
- `/board`
- `/projects`
