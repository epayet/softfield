# Milestone F378: Idea plate buttons: drop the rule that repeats .btn and keep their edges

> **State:** done · **Area:** factory · **Origin:** review · **From:** F374 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-09. Base: git tag `f378-simpler-in-factory-dashboard-static-dashboard-2-start`. Report: [`.softfield/reviews/f378-simpler-in-factory-dashboard-static-dashboard-2.md`](../reviews/f378-simpler-in-factory-dashboard-static-dashboard-2.md).
> Planted by the owner on 2026-12-09.

## Notes
Simpler: in factory_dashboard/static/dashboard.css, cut `.idea .btn` down to `padding: 0 14px`, since `.btn` already sets its font, spacing, capitals, border, height and cursor, and update the F364 comment above `.btn:disabled` that mentions its `border: 0` (about 2 lines). From F374's review.

## Why
`.idea .btn` in `factory_dashboard/static/dashboard.css` repeats what `.btn` already sets (font, letter spacing, capitals, height, cursor) and adds `border: 0`. That `border: 0` is not a repeat: it sits after `.btn.plain` and `.btn.build` with the same weight, so it wipes their edges on a review's idea plate. Plant and Edit first show as bare words and Plant and build loses its yellow edge, while the Plant box on `/planning` draws the same buttons with their edges. It is also why F364 had to give `.btn:disabled` its three-class `:is()` list.

## Outcome
`.idea .btn` holds only `padding: 0 14px`. A lit idea plate's Plant and Edit first get the rules' 1px edge and Plant and build the hazard edge, as everywhere else; switched off they stay dashed and grey.

## Done when
- `dashboard.css`'s `.idea .btn` rule is `padding: 0 14px` and nothing else
- on a thread with a review's ideas, a lit Plant on an idea plate has a solid top border, and Plant and build's border is the hazard colour
- an emptied box under Edit first still draws all three Plant buttons dashed (the F364 test)
- the F364 comment above `.btn:disabled` and the test comment in `tests/factory_dashboard/test_thread.py` no longer speak of `.idea .btn`'s `border: 0`

## Decisions
- **D1. The edges come back on purpose.** Dropping `border: 0` changes the plate's look, not just the file: the lit plain and build buttons gain the edge their class gives them everywhere else (one `.btn` look, as F364 D3 meant). Kept, because a borderless "Plant" reads as text, not a button, and the plate then matches the Plant box. Picture: `.softfield/cards/f378-mockup/idea-plate.html`.
- **D2. The `:is()` list stays.** With `border: 0` gone, `.btn:disabled` still has to outweigh `.btn.build` and `.btn.plain` (same weight, earlier in the file), so `.btn:is(.go, .build, .plain):disabled` stays; only its comment changes, to say it outweighs `.btn.build` and `.btn.plain` wherever they sit.
- **Builds on** F364 D3's switched-off look; **makes removable** nothing beyond the five declarations it cuts.

## Before and after
- `/planning/f364`

## Mock-up
`.softfield/cards/f378-mockup/idea-plate.html`

## Tickets
- `f378-01-idea-buttons-keep-their-edges` (developer)
