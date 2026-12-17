# Milestone F391: The Top plate turns into Bottom near the top of a long page

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-17. Base: git tag `f391-the-backlog-for-softfield-is-getting-start`. Report: [`.softfield/reviews/f391-the-backlog-for-softfield-is-getting.md`](../reviews/f391-the-backlog-for-softfield-is-getting.md).
> Planted by the owner on 2026-12-10.

## Notes
The backlog for softfield is getting long. Having the button that goes back to the top transform into go to the bottom instead when I'm an the top would help. Then goes back to go back to top

## Outcome
On a long page, the floating plate from F320 (A floating Top button, in the factory look, on every long page) has two faces: near the top it says **Bottom** and a press goes to the end of the page (on the board on a phone, the last of Planted's 109 cards); once more than a screen down it says **Top** again, as today.

## Today
`factory_dashboard/templates/base.html`'s f320-01 script hides the plate until `scrollY` passes one window height and hides it again below half of one. At the top of the board nothing takes you down: reaching #109 of Planted is a long thumb scroll.

## Decisions
Mock-up: `.softfield/cards/f391-mockup/top-or-bottom.html`.

- **D1 One plate, two faces.** The same `.to-top` button, not a second one. Its face follows the scroll:
  - `scrollY` below half a window height: **Bottom** face;
  - `scrollY` past one window height: **Top** face (today's);
  - in between: it keeps the face it had, so it never flickers (today's two thresholds, reused).
- **D2 Bottom shows only on a long page:** the page is taller than two window heights (`document.documentElement.scrollHeight > 2 * innerHeight`), the same "long page" F320 D1 meant. Shorter, the plate stays hidden at the top, as today. Checked on load, scroll and resize, so a page that grows (a live part, a stage pressed on the board) gets it on the next scroll.
- **D3 A press on Bottom** scrolls to `document.documentElement.scrollHeight` at the time of the press, smoothly, or at once under `prefers-reduced-motion`. Once past one screen the plate turns into Top by D1, so the next press goes back up.
- **D4 The look:** the Bottom face is the Top plate with its chevrons turned down (`transform: scaleY(-1)` on the SVG), its corner tick moved to the top corner, the word "Bottom" and `aria-label="Down to the bottom"`. The plate grows from 56 to 62 px wide, both faces, so "Bottom" fits at today's letter spacing. A class (`.down`) on the button switches the face; no new token, no status colour.
- **D5 Where it sits** doesn't change: F320 D4 and f320-02's `updateBottom` (above the order bar, the dock, the floor's card sheet; hidden on the floor's map page).
- **D6 Builds on** f320-01's button and scroll script and f320-02's placement; adds no mechanism and makes nothing removable. It runs after f320-02 (`depends_on`), which rewrites the same script.

## Tickets
| # | Ticket | Who | Diff. | After | What |
|---|--------|-----|-------|-------|------|
| 01 | top-plate-turns-into-bottom | D | 2 | f320-02 | D1–D5 |

## Before and after
- `/board`
- `/planning/f305`

## How to test
On a phone, open the board and press Planted: at the top, the plate at the bottom right says Bottom, chevrons down. Press it: you are at #109 and the plate says Top. Press Top: you are back at the plots and it says Bottom again. Open Projects (a short page): no plate at the top. Do the same on a computer.
