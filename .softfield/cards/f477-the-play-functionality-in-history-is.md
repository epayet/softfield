# Milestone F477: Remove the Play bar from the History page

> **State:** ready · **Origin:** owner
> Planted by the owner on 2026-12-28.

## Notes
The play functionality in history is pretty useless. Remove

## Expected outcome
The History page has no Play bar: under the choice of stretch come the cards, and nothing else on the page changes.

## Done when
- `/history` has no Play, ◀, ▶, speed or "Step N of M" line, on a phone and a wide screen
- the choice of stretch, the cards that fold, the job links and "When it was picked" work as before
- the script, styles, colour token and tests that only served the bar are gone

## Before and after
- `/history`

## What we know (2026-12-28)
- **The bar is self-contained.** F298, History, added it as a stretch (its D5). It is the `playbar` block and the page's only script in `factory_dashboard/templates/history.html`, the `.playbar` and `.now-ring` rules and the `--now-ring` token in `factory_dashboard/static/dashboard.css`, and tests with their helpers in `tests/factory_dashboard/test_history.py`. No Python route or data serves it, and nothing else uses the token.
- **The map has its own Replay** on `/floor` (`factory_dashboard/templates/floor.html`, `factory_dashboard/static/factory.js`, `replay` in `factory_dashboard/line_page.py`, `/line/replay`). It shares no code with the History's bar.
- **F10, Crates, still plans work on the map's Replay:** f10-01 and f10-02 are ready.
- **Two ready tickets touch the same files:** f476-01 (one line of the History's template, and its tests) and f468-03 (the test file's client). Neither is about the bar, so no order is needed.

## Decisions
- **D1. The whole bar goes**, with everything that only served it. This undoes D5 of F298, History, and the Play part of its D9.
- **D2. The map's Replay stays.** The note names the History, and F10, Crates, builds on the Replay.
- **D3. Nothing takes the bar's place.** The page already reads in order, newest first.
- **Builds on:** nothing new. **Makes removable:** all of the above, in the one ticket.

## Tickets
| # | ticket | who | difficulty | after | decisions |
|---|---|---|---|---|---|
| 01 | remove-the-play-bar | developer | 2 | none | D1 to D3 |

Mock-up, not opened in a browser yet: [`f477-mockup/no-play-bar.html`](f477-mockup/no-play-bar.html).
