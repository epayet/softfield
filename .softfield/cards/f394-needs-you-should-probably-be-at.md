# Milestone F394: Needs you back at the top of the Overview, gone when nothing waits

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-15. Base: git tag `f394-needs-you-should-probably-be-at-start`. Report: [`.softfield/reviews/f394-needs-you-should-probably-be-at.md`](../reviews/f394-needs-you-should-probably-be-at.md).
> Planted by the owner on 2026-12-14.

## Notes
needs you should probably be at the top of overview again. i put it down when it had lots of useless stuff but now i assume only the important stuff shows up, so it should be at the top and hidden when there's nothing important for me to look at

## What happens today (from the code and the dashboard, 2026-12-15)
- Needs you is the Overview's last panel, after While you were away (F97, Needs you steps aside, D1): `factory_dashboard/templates/overview.html` ends with the `#live-needs-you` div, the page's single poller, which holds `_partials/needs_you.html`.
- It already hides when nothing waits: `needs_you.html` draws the section only `{% if desks or needs %}`.
- What it holds now: one plate per project desk (video-game-guide 1, travel-companion 5, softfield 2), then any item on no desk (an ADR, a review that stopped). What stops the line (runner stopped, main red, idle queue) already sits in Now's "Line stopped" strip (F97 D3) and stays there. The reserve questions are gone (F97 D7).
- travel-companion's 5 are sign-offs reviewed 5 to 12 days ago: until they are signed off, the box shows every time.

## Expected outcome
Opening the Overview, what waits on the owner is the first thing on the page; when nothing does, Now is first as today.

## Done when
- f394-01 merged.
- To test: open the Overview on a phone with something on a desk. Needs you is the first panel, in its hazard-yellow frame, and Now starts right under it on the first screen. Clear every desk (or look at a project with none): Needs you is gone and Now is first, with no empty gap above it.

## Decisions
- **D1. Needs you goes back to the top**, full width above the Now and Queue row. The `#live-needs-you` poller moves with it, as it is (ids, attributes, what it selects). This replaces F97's D1 ("Needs you leaves the top for the bottom"); F97's D2–D5 stand: desks as count plates, line stops inside Now, the rest under the desks, tab count and phone notifications unchanged.
- **D2. Its full hazard frame again:** the `calm` class (F97's grey border with a yellow top edge, meant for a box at the bottom) leaves the panel, so it draws as `.panel.needs`. The `.panel.needs.calm` rule in `dashboard.css` goes with it (nothing else uses it).
- **D3. Hidden means no trace:** when nothing waits, the empty poller leaves no gap in the page's grid.
- **D4. Nothing new is built:** it reuses the panel, the poller and the hide rule F97 made; it removes only the `calm` rule.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | needs-you-back-on-top | D | 2 | – | D1–D3 |

A developer's: it moves one block of a template, drops a class and one CSS rule, and updates the panel-order test, following F97's own f97-01.

The mock-up: `.softfield/cards/f394-mockup/overview.html` (Today and Proposed, real values of 2026-12-15).

## Before and after
- `/`
