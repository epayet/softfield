# Milestone F352: Pressing Run on the Projects page opens the app's Logs box by itself

> **State:** done · **Area:** factory · **Origin:** review · **From:** F284 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-08. Base: git tag `f352-on-the-projects-page-open-the-start`. Report: [`.softfield/reviews/f352-on-the-projects-page-open-the.md`](../reviews/f352-on-the-projects-page-open-the.md).
> Planted by the owner on 2026-12-05.

## Notes
On the Projects page, open the Logs box by itself when I press Run, so I see the build start without another tap. From F284's review.

## Expected outcome
Pressing Run on an app's row opens the Logs box under it at once, as if Logs had been pressed too: the button reads "Logs ▾", the box asks for its lines straight away and then every 5 s, and the image build's lines appear there as the start begins. Logs still closes it, and nothing else opens it.

## Done when
- one press of Run shows the box open under that row, with its button at "Logs ▾" and `aria-expanded="true"`
- the build's lines reach the box without another tap
- a box already open stays open; Stop and Open don't open it; Logs still opens and closes it as before

## Decisions
- **D1. The Run button names its box.** In `factory_dashboard/templates/_partials/app_row.html`, Run carries `data-opens-tail="tail-<name lower>"`, the same id Logs' `aria-controls` names. Only Run gets it.
- **D2. projects.js opens it, never closes it.** The Logs block at the bottom of `factory_dashboard/static/projects.js` (F284 D7) handles a click on `[data-opens-tail]` too: if that box is hidden it shows it, calls its `sync()` and triggers `tail-open` on its `pre`, the same three steps a Logs press takes, shared in one small function. The Run post itself is untouched (htmx still swaps the row; the box sits outside it, so it stays open).
- **D3. The build shows by the box's own poll.** At the press the post hasn't answered, so the first lines may be the app's old ones; the box's 5 s poll brings the Build part once the row is busy. If the test shows the build later than the next poll, trigger `tail-open` once more when the Run answer has swapped the row (`htmx:afterSwap` on the new `.app-row` that is busy); otherwise leave it.
- **Builds on** F284 D7's box and its script; adds no endpoint, setting or style, and makes nothing removable.
- **No mock-up:** the page after a Run press is the picture Logs already draws when pressed (`.softfield/cards/f284-mockup/app-row.html`, Proposed): nothing new on screen, only when it opens.

## Tickets
- f352-01-run-opens-the-logs (developer)
