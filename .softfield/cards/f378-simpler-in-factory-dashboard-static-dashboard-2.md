# Milestone F378: Idea plate buttons: drop the rule that repeats .btn and keep their edges

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-09.

## Notes
Simpler: in factory_dashboard/static/dashboard.css, cut `.idea .btn` down to `padding: 0 14px`, since `.btn` already sets its font, spacing, capitals, border, height and cursor, and update the F364 comment above `.btn:disabled` that mentions its `border: 0` (about 2 lines). From F374's review.
