# Milestone F350: Cards planted to build carry the hazard stripe on the board

> **State:** done · **Area:** factory · **Origin:** review · **From:** F321 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-08. Base: git tag `f350-mark-cards-planted-to-build-on-start`. Report: [`.softfield/reviews/f350-mark-cards-planted-to-build-on.md`](../reviews/f350-mark-cards-planted-to-build-on.md).
> Planted by the owner on 2026-12-03.

## Notes
Mark cards planted to build on the board with the hazard stripe, so I can tell which tickets ran without me reading their plan. From F321's review.

## Expected outcome
On the board, a card whose plan was approved on its own (F321, Plant and build) carries a hazard stripe across its top and the words "planted to build" beside its key, from the moment it is planted to after its harvest. The legend says what the stripe means. Cards the owner approved by hand look as today.

## Done when
- F346 and F347 (approved on their own on 2026-12-03) show the stripe and "planted to build" on the board; F339 and F298 don't.
- The mark stays when the card is at work, ripe or harvested, and when a later plan on the same card is approved by hand.
- The legend under the field has "planted to build (striped top: its plan was approved without you)".

## How to test
1. Open the Board on softfield: F346 and F347, at the end of Planted, have a yellow-striped top and say "planted to build"; F339 just above them doesn't.
2. On a phone, the mark reads the same and the cards keep their height but for the stripe.

## Decisions
- **D1 What counts.** A milestone card is planted to build when any runner message on its card's thread (`planner_threads.card`, archived or not) starts with `BUILT` from `runner/requests.py` ("Approved on its own: you planted it to build", F321 D4). One query in `_cards` (`factory_dashboard/board.py`), beside `latest_messages`; bugs are never marked. The first plan ran without the owner, so a later hand-approved plan doesn't clear it.
- **D2 The card.** `Card` gains `built: bool`. `card_link` in `board.html` adds the class `built` and a `card-built` tag "planted to build" in the meta line, after the key and before "growing".
- **D3 The look.** `.card.built::before`: a 6 px `var(--stripe)` band across the card's top, and `.card-built` a plate-like tag in `--fg` on `--floor` with a `--hazard` border, as drawn in `.softfield/cards/f350-mockup/built-on-the-board.html`. No new token. The stripe sits on the top so it is never read as the bug's red left edge or the fast lane's square; it always comes with its words, so it is a mark, not ornament.
- **D4 The legend.** A third swatch, `swatch built`, "planted to build (striped top: its plan was approved without you)".
- **Builds on:** F321's runner line (`requests.BUILT`), the board's `Card` and its `started`/`card-growing` example. **Makes removable:** nothing: it adds a field, not a mechanism.

## Before and after
- `/board`
