# Milestone F320: A floating Top button, in the factory look, on every long page

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-17. Base: git tag `f320-a-back-to-top-button-in-start`. Report: [`.softfield/reviews/f320-a-back-to-top-button-in.md`](../reviews/f320-a-back-to-top-button-in.md).
> Planted by the owner on 2026-11-30.

## Notes
a back to top button in the theme of the factory wolud be cool, the board is getting long to scroll. probably floating

## Outcome
On any long page, once the owner is more than a screen down, a factory-themed Top plate floats at the bottom right; one press goes back to the top. On the board on a phone that means the stage plots, so switching stage from deep in Planted (83 cards) is two taps.

## Today
Nothing takes you back up. On a phone, `base.html`'s f42-02 script brings the top bar back on any scroll up, but the page itself stays where it is; on the board the plots that switch stage are at the top, above 60 to 80 cards.

## Decisions
Mock-up: `.softfield/cards/f320-mockup/back-to-top.html`.

- **D1 Every page, not the board only:** the button lives in `factory_dashboard/templates/base.html`, so threads, milestone pages and Tickets get it for the same cost. A page shorter than two screens never shows it (D2).
- **D2 When it shows:** once `scrollY` is past one window height; it goes again above that. It appears and goes without blinking (a short fade, none under `prefers-reduced-motion`).
- **D3 What a press does:** scrolls to the top, smoothly, or at once under `prefers-reduced-motion`. On a phone the top bar comes back by itself (f42-02 already shows it at the top).
- **D4 Where it sits:** bottom right, 16 px from the edges plus the safe area; above whatever covers the bottom of the screen: the board's order bar (`body.has-order-bar`), the thread and review's sticky `.dock` on a phone, the floor's phone card sheet (`#crate-card`). It never covers a button. Hidden on the floor's map page (`.map-page`), which doesn't scroll.
- **D5 The look:** the mock-up's Proposed, bolder version: a `--plate` with the `--notch` corner, a `--stripe` edge on the left, a corner tick in `--tick`, a double chevron in `--hazard` and the word "Top" in `--display`; a `<button>` with `aria-label="Back to the top"`, at least 44 px. No new token, no status or agent colour.
- **D6 Builds on** base.html's scroll script and dashboard.css's tokens; makes nothing removable: f42-02's top bar stays, as the way back to the tabs without going to the top.

## Tickets
| # | Ticket | Who | Diff. | After | What |
|---|--------|-----|-------|-------|------|
| 01 | back-to-top-plate | D | 2 | – | D1–D5 |
| 02 | top-plate-follows-the-bottom-bars | L | 1 | – | D4: the review's finding F1. Lands the escalation's finished work from commit `79614d42` (blocked on 2026-12-02 only because the resumed escalation wrote its decision in the wrong folder, which F331 fixes) |

## Before and after
- `/board`
- `/planning/f305`

## Not in this card
- A sticky row of stage plots on the phone board: it would cost a line above the fold on every scroll, where what's running comes first. A card of its own if the Top plate isn't enough.

## How to test
On a phone, open the board, tap Planted and scroll down to the last cards: the Top plate shows at the bottom right. Press it: you are back at the plots. Drag a card: the plate rises above the order bar. Open a long thread (F305): the plate sits above the Send box. On a short page (Projects), it never shows. Do the same on a computer.
