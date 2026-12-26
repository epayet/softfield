# Milestone F374: Drop three unused button rules from the dashboard stylesheet

> **State:** done · **Area:** factory · **Origin:** review · **From:** F364 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-09. Base: git tag `f374-simpler-in-factory-dashboard-static-dashboard-start`. Report: [`.softfield/reviews/f374-simpler-in-factory-dashboard-static-dashboard.md`](../reviews/f374-simpler-in-factory-dashboard-static-dashboard.md).
> Planted by the owner on 2026-12-08.

## Notes
Simpler: in factory_dashboard/static/dashboard.css, drop `.idea .btn.solid` and `.idea .btn.line`, which no template uses any more, and `.btn.first:disabled`, which `.btn:disabled` now covers (about 3 lines). From F364's review.

## Decisions
- **D1, the three rules go, nothing else:** `.idea .btn.solid`, `.idea .btn.line` and `.btn.first:disabled` leave `factory_dashboard/static/dashboard.css`. No template, script or Python file puts `solid` or `line` on a `.btn` (checked 2026-12-08). `.btn:disabled` (F364 D3) sits later in the file with the same weight as `.btn.first` and the same declarations, so a switched-off Approve first… keeps its dashed look.
- **D2, `.btn.first:disabled i` stays:** it hides the stripe on a switched-off Approve first…, which `.btn:disabled` doesn't do.
- **D3, no mock-up:** nothing on screen changes; the test pins that the disabled Approve first… still looks like the disabled Approve plan.

## Tickets
- `f374-01-drop-dead-button-rules` (developer)
