# Milestone F433: A weekly report's plates show the same edges as a review's

> **State:** done · **Area:** factory · **Origin:** review · **From:** F380 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-27. Base: git tag `f433-on-a-weekly-report-an-idea-start`. Report: [`.softfield/reviews/f433-on-a-weekly-report-an-idea.md`](../reviews/f433-on-a-weekly-report-an-idea.md).
> Planted by the owner on 2026-12-25.

## Notes
On a weekly report, an idea's plate doesn't show its dashed "on its way" edge or its fast lane edge, because .report-read .idea in factory_dashboard/static/dashboard.css draws its own borders over them: drop those border lines so a report's plates look like a review's. From F380's review.

## Expected outcome
On a weekly report, an idea's plate and a memory line's plate look as they do on a review: the left edge in their area's colour, a dashed yellow edge once sent, a yellow edge with the Fast lane switch on.

## Done when
- on a report, an idea on its way has a dashed yellow edge
- on a report, turning on an idea's Fast lane switch turns its edge yellow, the left edge keeping its area's colour
- on a report, a plate at rest has the same 4px left edge in its area's colour as on a review
- all gates pass

## What I found (2026-12-25)
- `.report-read .idea` in `factory_dashboard/static/dashboard.css` weighs the same as `.idea.on-its-way` and `.idea.lane-on` and comes later in the file, so its `border` and `border-left` win over both.
- The same rule makes every report plate's left edge yellow, whatever its area, the memory plates' too (`_partials/memory_line.html` draws `.idea.memory`).
- Its `background` repeats `.idea`'s; its `padding` is a few pixels tighter than a review's. `.report-read .idea q` changes nothing: `.idea` is a flex column, so its `q` is a block already, and `.idea q` sets `quotes: none`.
- `test_an_idea_on_its_way_shows_the_dashed_plate` in `tests/factory_dashboard/test_reports.py` reads the class only, so it passed all along.

## Decisions
- **D1.** `.report-read .idea` keeps only what places the plate in the report: `max-width: 72ch` and its 10px bottom margin. Its borders, background and padding go, and so does `.report-read .idea q`.
- **D2.** The In short bullets (`.report-read .short li`) keep their yellow left edge: they are not idea plates.
- **Builds on** the shared `.idea` rules (F164, F380); **makes removable** the declarations D1 cuts, removed in the same ticket.

## Before and after
- `/reports/2026-12-14`
- `/reports/2026-12-14`, tap "Fast lane"
- `/reports/2026-12-14?scope=travel-companion`

## Tickets
- f433-01-report-plates-keep-their-edges (developer): D1, D2
