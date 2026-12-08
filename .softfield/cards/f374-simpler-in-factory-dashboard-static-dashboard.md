# Milestone F374: Drop three unused button rules from the dashboard stylesheet

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-08.

## Notes
Simpler: in factory_dashboard/static/dashboard.css, drop `.idea .btn.solid` and `.idea .btn.line`, which no template uses any more, and `.btn.first:disabled`, which `.btn:disabled` now covers (about 3 lines). From F364's review.
